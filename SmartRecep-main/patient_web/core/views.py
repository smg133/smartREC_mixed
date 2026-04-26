# core/views.py

from datetime import datetime, timedelta, time

from django.utils.dateparse import parse_datetime
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.decorators import login_required
from django.db import models, transaction
from django.http import (
    Http404,
    HttpResponseBadRequest,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

import json
import os

from .models import Appointment, DoctorProfile, PatientLog, PatientVisitEntry, Slot, Specialty
from .forms import SimpleLoginForm

User = get_user_model()

# Optional forms – may or may not exist depending on project
try:
    from .forms import SimpleRegisterForm
except ImportError:  # doctor_web doesn’t have this
    SimpleRegisterForm = None

try:
    from .forms import DoctorRegisterForm, DoctorProfileForm
except ImportError:  # patient_web doesn’t have these
    DoctorRegisterForm = None
    DoctorProfileForm = None


# ========= HELPERS =========


def _ensure_slots_for_next_days(doctor, days=10):
    """
    Ensure the doctor has 30-minute slots from 06:00 to 18:00
    for the next `days` calendar days.
    """
    tz = timezone.get_current_timezone()
    today = timezone.localdate()

    for offset in range(days):
        day = today + timedelta(days=offset)

        start_dt = datetime.combine(day, time(hour=6, tzinfo=tz))
        end_dt = datetime.combine(day, time(hour=18, tzinfo=tz))

        t = start_dt
        while t < end_dt:
            slot_end = t + timedelta(minutes=30)

            if not Slot.objects.filter(
                doctor=doctor,
                start=t,
                end=slot_end,
            ).exists():
                Slot.objects.create(
                    doctor=doctor,
                    start=t,
                    end=slot_end,
                )

            t = slot_end


# ========= CORE / AUTH =========


def home(request):
    """
    Redirect based on role when already authenticated.
    """
    if request.user.is_authenticated:
        role = getattr(request.user, "role", None)
        if role == User.Role.DOCTOR:
            return redirect("doctor_dashboard")
        elif role == User.Role.PATIENT:
            return redirect("patient_dashboard")
    return redirect("login")


def login_view(request):
    if request.user.is_authenticated:
        return home(request)

    if request.method == "POST":
        form = SimpleLoginForm(request.POST)
        if form.is_valid():
            login_input = form.cleaned_data["login"].strip()
            pwd = form.cleaned_data["password"]

            # Try username
            user = authenticate(request, username=login_input, password=pwd)

            # Try email
            if user is None:
                try:
                    u = User.objects.get(email__iexact=login_input)
                    user = authenticate(
                        request,
                        username=u.username,
                        password=pwd,
                    )
                except User.DoesNotExist:
                    user = None

            if user is not None:
                login(request, user)
                messages.success(request, "Signed in successfully.")
                return home(request)

            messages.error(request, "Invalid credentials.")
    else:
        form = SimpleLoginForm()

    return render(request, "core/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.info(request, "Signed out.")
    return redirect("login")


def register_view(request):
    """
    For the patient project we use SimpleRegisterForm.
    For the doctor project we use DoctorRegisterForm.
    Whichever exists in this app is the one we use.
    """
    if request.user.is_authenticated:
        return home(request)

    FormClass = SimpleRegisterForm or DoctorRegisterForm
    if FormClass is None:
        raise Http404("No registration form configured in this service.")

    if request.method == "POST":
        form = FormClass(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created. Welcome!")
            role = getattr(user, "role", None)
            if role == User.Role.DOCTOR:
                return redirect("doctor_dashboard")
            return redirect("patient_dashboard")
    else:
        form = FormClass()

    return render(request, "core/register.html", {"form": form})


# ========= DASHBOARDS =========


@login_required
def patient_dashboard(request):
    """
    Patient dashboard.

    Behaviour:
    - By default (/patient/) the page does NOT auto-select any doctor.
      It just shows the message "Select a doctor from Doctors tab..."
      and the calendar stays empty.
    - When you click "View calendar" on a doctor card, you should hit
      /patient/?doctor=<id> and then we show THAT doctor's availability.
    """
    if getattr(request.user, "role", None) not in (
        User.Role.PATIENT,
        User.Role.ADMIN,
    ) and not request.user.is_staff:
        messages.error(request, "Patient access only.")
        return redirect("home")

    doctors = User.objects.filter(role=User.Role.DOCTOR).order_by(
        "first_name", "last_name"
    )

    selected_doctor = None
    doctor_id = request.GET.get("doctor")

    if doctor_id:
        try:
            selected_doctor = doctors.get(pk=doctor_id)
        except User.DoesNotExist:
            selected_doctor = None

    # NO fallback to first doctor – only show calendar when explicitly asked.
    return render(
        request,
        "core/patient_dashboard.html",
        {
            "selected_doctor": selected_doctor,
            "doctors": doctors,
        },
    )


@login_required
def doctor_dashboard(request):
    if getattr(request.user, "role", None) != User.Role.DOCTOR and not request.user.is_staff:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    _ensure_slots_for_next_days(request.user, days=10)

    free_slots = Slot.objects.filter(
        doctor=request.user,
        is_booked=False,
        start__gte=timezone.now(),
    ).order_by("start")[:50]

    return render(
        request,
        "core/doctor_dashboard.html",
        {
            "free_slots": free_slots,
        },
    )


# ========= PROFILE (doctor side) =========


@login_required
def profile_view(request):
    """
    View doctor profile details.
    In the patient project we just 404 – it’s not used there.
    """
    if DoctorProfileForm is None:
        raise Http404("Doctor profile not available in this portal.")

    if getattr(request.user, "role", None) != User.Role.DOCTOR:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    profile, _ = DoctorProfile.objects.get_or_create(user=request.user)
    return render(request, "core/doctor_profile.html", {"profile": profile})


@login_required
def doctor_profile_edit(request):
    """
    Edit doctor specialties + bio.
    Only works in the doctor portal (DoctorProfileForm exists).
    """
    if DoctorProfileForm is None:
        raise Http404("Doctor profile editing not available in this portal.")

    if getattr(request.user, "role", None) != User.Role.DOCTOR:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    profile, _ = DoctorProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = DoctorProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated.")
            return redirect("doctor_profile")
    else:
        form = DoctorProfileForm(instance=profile)

    return render(
        request,
        "core/doctor_profile_edit.html",
        {"form": form},
    )


# ========= DOCTORS DIRECTORY (patient) =========


@login_required
def doctors_list(request):
    """
    List all doctors with specialties & bio for patients to browse.
    """
    if getattr(request.user, "role", None) not in (
        User.Role.PATIENT,
        User.Role.ADMIN,
    ) and not request.user.is_staff:
        messages.error(request, "Patient access only.")
        return redirect("home")

    doctors = User.objects.filter(role=User.Role.DOCTOR)

    q = request.GET.get("q", "").strip()
    if q:
        doctors = doctors.filter(
            models.Q(first_name__icontains=q)
            | models.Q(last_name__icontains=q)
            | models.Q(email__icontains=q)
            | models.Q(username__icontains=q)
            | models.Q(doctorprofile__bio__icontains=q)
            | models.Q(doctorprofile__specialties__name__icontains=q)
        ).distinct()

    specialty_id = request.GET.get("specialty")
    if specialty_id:
        doctors = doctors.filter(
            doctorprofile__specialties__id=specialty_id
        ).distinct()

    doctors = doctors.prefetch_related("doctorprofile__specialties").order_by(
        "first_name",
        "last_name",
    )
    specialties = Specialty.objects.all().order_by("name")

    return render(
        request,
        "core/doctors_list.html",
        {
            "doctors": doctors,
            "specialties": specialties,
            "q": q,
            "selected_specialty": specialty_id,
        },
    )


def doctors_directory(request):
    return doctors_list(request)


# ========= APPOINTMENT PAGES (HTML) =========


@login_required
def patient_appointments(request):
    if getattr(request.user, "role", None) != User.Role.PATIENT:
        return redirect("home")

    appts = (
        Appointment.objects.filter(patient=request.user)
        .select_related("doctor", "slot")
        .order_by("-created_at")
    )

    return render(request, "core/patient_appointments.html", {"appointments": appts})


@login_required
def doctor_appointments(request):
    """
    Doctor view: list appointment requests & confirmed visits.
    """
    if getattr(request.user, "role", None) != User.Role.DOCTOR:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    appts = (
        Appointment.objects.filter(doctor=request.user)
        .select_related("slot", "patient")
        .order_by("-created_at")
    )

    return render(
        request,
        "core/doctor_requests.html",
        {"appointments": appts},
    )


@login_required
def doctor_appointment_action(request, pk, action):
    """
    Doctor accepts / declines an appointment.
    URL: /doctor/appointments/<pk>/<accept|decline>/
    """
    if getattr(request.user, "role", None) != User.Role.DOCTOR:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    appt = get_object_or_404(Appointment, pk=pk, doctor=request.user)

    if action == "accept":
        appt.status = Appointment.Status.CONFIRMED
        if appt.slot:
            appt.slot.is_booked = True
            appt.slot.save(update_fields=["is_booked"])
        messages.success(request, "Appointment accepted.")
    elif action == "decline":
        appt.status = Appointment.Status.DECLINED
        if appt.slot:
            appt.slot.is_booked = False
            appt.slot.save(update_fields=["is_booked"])
        messages.info(request, "Appointment declined.")
    else:
        return HttpResponseBadRequest("Invalid action")

    appt.save(update_fields=["status"])
    return redirect("doctor_appointments")


# ========= JSON APIs =========


@login_required
def api_slots(request):
    """
    Return slots for FullCalendar.

    Behaviour:
    - For doctors: returns THEIR slots.
    - For patients: requires ?doctor_id=<id> (or ?doctor=).
    - "Expired" = slot.end <= now.
    - Only PENDING/CONFIRMED appointments are treated as booked.
    - Title style: "08:00 - 08:30 - Available/Booked/Expired".
    """
    role = getattr(request.user, "role", None)

    start_param = request.GET.get("start")
    end_param = request.GET.get("end")

    doctor = None

    if role == User.Role.DOCTOR or request.user.is_staff:
        doctor = request.user
    else:
        doctor_id = request.GET.get("doctor_id") or request.GET.get("doctor")
        if doctor_id:
            try:
                doctor = User.objects.get(pk=doctor_id, role=User.Role.DOCTOR)
            except User.DoesNotExist:
                doctor = None

    if doctor is None:
        return JsonResponse([], safe=False)

    slots = Slot.objects.filter(doctor=doctor, is_removed=False)

    if start_param:
        start_dt = parse_datetime(start_param)
        if start_dt:
            slots = slots.filter(start__gte=start_dt)

    if end_param:
        end_dt = parse_datetime(end_param)
        if end_dt:
            slots = slots.filter(start__lt=end_dt)

    now = timezone.now()
    events = []

    for slot in slots:
        appointment = getattr(slot, "appointment", None)

        has_active_appointment = (
            appointment is not None
            and appointment.status
            in (Appointment.Status.PENDING, Appointment.Status.CONFIRMED)
        )

        in_past = slot.end <= now

        # Status + colors
        if in_past:
            display_status = "Expired"
            bg = "#9ca3af"   # gray
            border = "#9ca3af"
            bookable = False
        elif has_active_appointment:
            display_status = "Booked"
            bg = "#6b7280"   # darker gray
            border = "#6b7280"
            bookable = False
        else:
            display_status = "Available"
            bg = "#06b6d4"   # teal
            border = "#06b6d4"
            bookable = True

        # 24-hour style like in your screenshot
        label_start = slot.start.strftime("%H:%M")
        label_end = slot.end.strftime("%H:%M")

        events.append(
            {
                "id": slot.id,
                "title": f"{label_start} - {label_end} - {display_status}",
                "start": slot.start.isoformat(),
                "end": slot.end.isoformat(),
                "backgroundColor": bg,
                "borderColor": border,
                "extendedProps": {
                    # Doctor modal
                    "hasAppointment": has_active_appointment,
                    "appointmentId": appointment.id if appointment else None,
                    "patientName": (
                        (appointment.patient.get_full_name() or appointment.patient.username)
                        if appointment
                        else ""
                    ),
                    "status": appointment.status if appointment else "",
                    "reason": appointment.reason if appointment else "",
                    "notes": appointment.notes if appointment else "",
                    # For both UIs
                    "displayStatus": display_status,
                    "bookable": bookable,
                    "isExpired": in_past,
                    "isPast": in_past,  # compatibility flag
                },
            }
        )

    return JsonResponse(events, safe=False)


@login_required
def api_my_appointments(request):
    """
    JSON for appointments for the logged-in user.

    Two modes:
    - Default: return a simple list (as before).
    - Calendar mode: if ?as_events=1, return FullCalendar events for
      the PATIENT's upcoming appointments only.
    """
    as_events = request.GET.get("as_events") == "1"
    start_param = request.GET.get("start")
    end_param = request.GET.get("end")

    role = getattr(request.user, "role", None)

    # ========== PATIENT ==========
    if role == User.Role.PATIENT:
        qs = Appointment.objects.filter(patient=request.user)

        # ---- Calendar events mode for patient dashboard ----
        if as_events:
            qs = qs.select_related("slot", "doctor")

            now = timezone.now()

            # Upcoming only, with a slot, and only pending/confirmed
            qs = qs.filter(
                slot__isnull=False,
                slot__start__gte=now,
                status__in=[
                    Appointment.Status.PENDING,
                    Appointment.Status.CONFIRMED,
                ],
            )

            # Optional date range from FullCalendar
            if start_param:
                start_dt = parse_datetime(start_param)
                if start_dt:
                    qs = qs.filter(slot__start__gte=start_dt)

            if end_param:
                end_dt = parse_datetime(end_param)
                if end_dt:
                    qs = qs.filter(slot__start__lt=end_dt)

            events = []
            for a in qs:
                # Colors based on status
                if a.status == Appointment.Status.CONFIRMED:
                    status_label = "Confirmed"
                    bg = "#22c55e"     # green
                    border = "#22c55e"
                else:  # PENDING
                    status_label = "Pending"
                    bg = "#f59e0b"     # amber
                    border = "#f59e0b"

                start = a.slot.start
                end = a.slot.end

                start_label = start.strftime("%H:%M")
                end_label = end.strftime("%H:%M")

                doctor_name = a.doctor.get_full_name() or a.doctor.username

                events.append(
                    {
                        "id": a.id,
                        "title": f"{start_label} - {end_label} - {doctor_name} ({status_label})",
                        "start": start.isoformat(),
                        "end": end.isoformat(),
                        "backgroundColor": bg,
                        "borderColor": border,
                        "extendedProps": {
                            "doctorName": doctor_name,
                            "status": a.status,
                            "statusLabel": status_label,
                            "reason": a.reason or "",
                            "notes": a.notes or "",
                        },
                    }
                )

            return JsonResponse(events, safe=False)

        # ---- Old simple list mode (unchanged) ----
        qs = qs.select_related("slot", "doctor", "patient").order_by("-created_at")
        data = [
            {
                "id": a.id,
                "doctor": a.doctor.get_full_name() or a.doctor.username,
                "patient": a.patient.get_full_name() or a.patient.username,
                "status": a.status,
                "price_due": float(a.price_due),
                "start": a.slot.start.isoformat() if a.slot else None,
                "end": a.slot.end.isoformat() if a.slot else None,
            }
            for a in qs
        ]
        return JsonResponse(data, safe=False)

    # ========== DOCTOR OR OTHER ROLES (keep old behaviour) ==========
    if role == User.Role.DOCTOR:
        appts = Appointment.objects.filter(doctor=request.user)
    else:
        appts = Appointment.objects.none()

    data = [
        {
            "id": a.id,
            "doctor": a.doctor.get_full_name() or a.doctor.username,
            "patient": a.patient.get_full_name() or a.patient.username,
            "status": a.status,
            "price_due": float(a.price_due),
            "start": a.slot.start.isoformat() if a.slot else None,
            "end": a.slot.end.isoformat() if a.slot else None,
        }
        for a in appts.select_related("slot", "doctor", "patient")
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt
@require_POST
@login_required
def api_book(request):
    """
    Patient sends a booking *request* for an available slot.
    """
    user = request.user
    if getattr(user, "role", None) != User.Role.PATIENT and not user.is_staff:
        return JsonResponse({"error": "Patient access only."}, status=403)

    slot_id = request.POST.get("slot_id")
    doctor_id = request.POST.get("doctor_id")
    reason = (request.POST.get("reason") or "").strip()
    notes = (request.POST.get("notes") or "").strip()

    if not slot_id or not doctor_id:
        return JsonResponse({"error": "Missing slot_id or doctor_id."}, status=400)

    try:
        slot_id_int = int(slot_id)
        doctor_id_int = int(doctor_id)
    except ValueError:
        return JsonResponse({"error": "Invalid IDs."}, status=400)

    try:
        with transaction.atomic():
            slot = (
                Slot.objects.select_for_update()
                .select_related("doctor")
                .get(pk=slot_id_int, doctor_id=doctor_id_int)
            )

            if slot.end <= timezone.now():
                return JsonResponse(
                    {"error": "This slot is already in the past."},
                    status=400,
                )

            existing = Appointment.objects.filter(
                slot=slot,
                status__in=[
                    Appointment.Status.PENDING,
                    Appointment.Status.CONFIRMED,
                ],
            ).exists()
            if existing:
                return JsonResponse(
                    {"error": "This slot is no longer available."},
                    status=400,
                )

            appt = Appointment.objects.create(
                doctor=slot.doctor,
                patient=user,
                slot=slot,
                status=Appointment.Status.PENDING,
                reason=reason,
                notes=notes,
            )

    except Slot.DoesNotExist:
        return JsonResponse({"error": "Slot not found."}, status=404)

    return JsonResponse(
        {
            "ok": True,
            "appointment_id": appt.id,
            "status": appt.status,
            "message": "Request sent to doctor for approval.",
        }
    )


# ========= DOCTOR SLOT / APPOINTMENT API ACTIONS =========


@login_required
def doctor_delete_slot(request, pk):
    """
    Allow a doctor (or staff) to remove an AVAILABLE slot.
    If the slot is booked or has an appointment, we block deletion.
    """
    if request.method != "POST":
        return HttpResponseBadRequest("POST only")

    slot = get_object_or_404(Slot, pk=pk)

    if request.user != slot.doctor and not request.user.is_staff:
        return HttpResponseBadRequest("Not allowed")

    if slot.is_booked or Appointment.objects.filter(slot=slot).exists():
        messages.error(request, "You cannot delete a booked slot.")
        return redirect("doctor_dashboard")

    slot.delete()
    messages.success(request, "Slot removed.")
    return redirect("doctor_dashboard")


@csrf_exempt
@login_required
@require_POST
def api_doctor_delete_slot(request, slot_id):
    """
    Delete a FREE slot for the current doctor.
    URL: /api/doctor/slot/<slot_id>/delete/
    """
    if getattr(request.user, "role", None) != User.Role.DOCTOR and not request.user.is_staff:
        return JsonResponse({"error": "Doctor access only."}, status=403)

    slot = get_object_or_404(
        Slot,
        pk=slot_id,
        doctor=request.user,
        is_booked=False,
    )

    slot.delete()
    return JsonResponse({"ok": True})


@csrf_exempt
@login_required
@require_POST
def api_doctor_cancel_appointment(request, appointment_id):
    """
    Doctor cancels an appointment from the calendar modal.
    """
    appointment = get_object_or_404(
        Appointment,
        pk=appointment_id,
        doctor=request.user,
    )

    appointment.status = Appointment.Status.CANCELLED

    if appointment.slot:
        appointment.slot.is_booked = False
        appointment.slot.save(update_fields=["is_booked"])

    appointment.save(update_fields=["status"])

    return JsonResponse({"ok": True})


# ========= PATIENT LOG (website UI) =========


@login_required
def patient_log_view(request):
    """Patient reads their own medical log and visit history."""
    if getattr(request.user, "role", None) != User.Role.PATIENT:
        return redirect("home")

    log, _ = PatientLog.objects.get_or_create(patient=request.user)
    visits = log.visits.select_related("doctor", "appointment").order_by("-visit_date")

    return render(request, "core/patient_log.html", {"log": log, "visits": visits})


@login_required
def doctor_patient_log_view(request, patient_id):
    """Doctor views and edits a specific patient's log."""
    if getattr(request.user, "role", None) != User.Role.DOCTOR and not request.user.is_staff:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    patient = get_object_or_404(User, pk=patient_id, role=User.Role.PATIENT)
    log, _ = PatientLog.objects.get_or_create(patient=patient)

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "update_log":
            log.blood_type = request.POST.get("blood_type", log.blood_type).strip()
            log.allergies = request.POST.get("allergies", log.allergies).strip()
            log.chronic_conditions = request.POST.get("chronic_conditions", log.chronic_conditions).strip()
            log.current_medications = request.POST.get("current_medications", log.current_medications).strip()
            log.general_notes = request.POST.get("general_notes", log.general_notes).strip()
            log.save()
            messages.success(request, "Patient log updated.")

        elif action == "add_visit":
            visit_date = request.POST.get("visit_date")
            if visit_date:
                appt_id = request.POST.get("appointment_id") or None
                appt = None
                if appt_id:
                    try:
                        appt = Appointment.objects.get(pk=appt_id, doctor=request.user, patient=patient)
                    except Appointment.DoesNotExist:
                        pass

                PatientVisitEntry.objects.create(
                    log=log,
                    appointment=appt,
                    doctor=request.user,
                    visit_date=visit_date,
                    diagnosis=request.POST.get("diagnosis", "").strip(),
                    treatment=request.POST.get("treatment", "").strip(),
                    prescription=request.POST.get("prescription", "").strip(),
                    follow_up_notes=request.POST.get("follow_up_notes", "").strip(),
                )
                messages.success(request, "Visit entry added.")

        return redirect("doctor_patient_log", patient_id=patient_id)

    visits = log.visits.select_related("doctor", "appointment").order_by("-visit_date")
    appointments = Appointment.objects.filter(
        doctor=request.user,
        patient=patient,
        status=Appointment.Status.CONFIRMED,
    ).order_by("-created_at")

    return render(request, "core/doctor_patient_log.html", {
        "patient": patient,
        "log": log,
        "visits": visits,
        "appointments": appointments,
    })


@login_required
def doctor_patients_list(request):
    """Doctor sees all patients who have had appointments with them."""
    if getattr(request.user, "role", None) != User.Role.DOCTOR and not request.user.is_staff:
        messages.error(request, "Doctor access only.")
        return redirect("home")

    patient_ids = Appointment.objects.filter(
        doctor=request.user,
    ).values_list("patient_id", flat=True).distinct()

    patients = User.objects.filter(pk__in=patient_ids, role=User.Role.PATIENT).order_by(
        "first_name", "last_name"
    )

    return render(request, "core/doctor_patients_list.html", {"patients": patients})


# ========= AI AGENT REST API =========
# All routes prefixed /api/agent/
# Authenticated with a shared static token from env: AGENT_API_TOKEN


def _agent_auth(request):
    """Returns True if the request carries the correct agent token."""
    token = os.environ.get("AGENT_API_TOKEN", "")
    if not token:
        return False
    auth_header = request.headers.get("Authorization", "")
    return auth_header == f"Bearer {token}"


def _agent_forbidden():
    return JsonResponse({"error": "Unauthorized."}, status=401)


@csrf_exempt
def agent_api_doctors(request):
    """GET /api/agent/doctors/ — list all doctors with id, name, specialties."""
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "GET":
        return JsonResponse({"error": "GET only."}, status=405)

    doctors = (
        User.objects.filter(role=User.Role.DOCTOR)
        .prefetch_related("doctorprofile__specialties")
        .order_by("first_name", "last_name")
    )

    data = []
    for d in doctors:
        profile = getattr(d, "doctorprofile", None)
        specialties = (
            [s.name for s in profile.specialties.all()] if profile else []
        )
        data.append({
            "id": d.id,
            "name": d.get_full_name() or d.username,
            "email": d.email,
            "specialties": specialties,
            "bio": profile.bio if profile else "",
        })

    return JsonResponse({"doctors": data})


@csrf_exempt
def agent_api_slots(request):
    """GET /api/agent/slots/?doctor_id=X — available (unbooked, future) slots."""
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "GET":
        return JsonResponse({"error": "GET only."}, status=405)

    doctor_id = request.GET.get("doctor_id")
    if not doctor_id:
        return JsonResponse({"error": "doctor_id required."}, status=400)

    try:
        doctor = User.objects.get(pk=doctor_id, role=User.Role.DOCTOR)
    except User.DoesNotExist:
        return JsonResponse({"error": "Doctor not found."}, status=404)

    _ensure_slots_for_next_days(doctor, days=10)

    now = timezone.now()
    slots = Slot.objects.filter(
        doctor=doctor,
        start__gte=now,
        is_booked=False,
    ).exclude(
        appointment__status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]
    ).order_by("start")[:50]

    data = [
        {"id": s.id, "start": s.start.isoformat(), "end": s.end.isoformat()}
        for s in slots
    ]

    return JsonResponse({"slots": data})


@csrf_exempt
def agent_api_book(request):
    """
    POST /api/agent/book/
    Body JSON: {doctor_id, slot_id, patient_email, patient_name, reason, phone}
    Creates patient account if not found. Returns appointment_id.
    """
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "POST":
        return JsonResponse({"error": "POST only."}, status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    doctor_id = body.get("doctor_id")
    slot_id = body.get("slot_id")
    patient_email = (body.get("patient_email") or "").strip().lower()
    patient_name = (body.get("patient_name") or "").strip()
    reason = (body.get("reason") or "").strip()
    phone = (body.get("phone") or "").strip()

    if not all([doctor_id, slot_id, patient_email]):
        return JsonResponse({"error": "doctor_id, slot_id and patient_email are required."}, status=400)

    try:
        doctor = User.objects.get(pk=doctor_id, role=User.Role.DOCTOR)
    except User.DoesNotExist:
        return JsonResponse({"error": "Doctor not found."}, status=404)

    # Lookup or create patient by email
    patient = User.objects.filter(email__iexact=patient_email, role=User.Role.PATIENT).first()
    if not patient:
        username = patient_email.split("@")[0]
        base = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base}{counter}"
            counter += 1

        first = ""
        last = ""
        if patient_name:
            parts = patient_name.split(" ", 1)
            first = parts[0]
            last = parts[1] if len(parts) > 1 else ""

        patient = User.objects.create_user(
            username=username,
            email=patient_email,
            first_name=first,
            last_name=last,
            role=User.Role.PATIENT,
        )
        patient.set_unusable_password()
        patient.save()

    # Update name if provided and still blank
    if patient_name and not patient.get_full_name().strip():
        parts = patient_name.split(" ", 1)
        patient.first_name = parts[0]
        patient.last_name = parts[1] if len(parts) > 1 else ""
        patient.save(update_fields=["first_name", "last_name"])

    # Book slot atomically
    try:
        with transaction.atomic():
            slot = (
                Slot.objects.select_for_update()
                .get(pk=slot_id, doctor=doctor)
            )

            if slot.end <= timezone.now():
                return JsonResponse({"error": "Slot is in the past."}, status=400)

            already = Appointment.objects.filter(
                slot=slot,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).exists()
            if already:
                return JsonResponse({"error": "Slot is no longer available."}, status=409)

            appt = Appointment.objects.create(
                doctor=doctor,
                patient=patient,
                slot=slot,
                status=Appointment.Status.CONFIRMED,
                reason=reason,
            )
            slot.is_booked = True
            slot.save(update_fields=["is_booked"])

    except Slot.DoesNotExist:
        return JsonResponse({"error": "Slot not found."}, status=404)

    # Ensure patient log exists
    PatientLog.objects.get_or_create(patient=patient)

    return JsonResponse({
        "ok": True,
        "appointment_id": appt.id,
        "patient_id": patient.id,
        "status": appt.status,
        "slot_start": slot.start.isoformat(),
        "slot_end": slot.end.isoformat(),
    })


@csrf_exempt
def agent_api_reschedule(request, appointment_id):
    """
    PATCH /api/agent/appointments/<id>/reschedule/
    Body JSON: {slot_id}
    Moves the appointment to a new slot.
    """
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "PATCH":
        return JsonResponse({"error": "PATCH only."}, status=405)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    new_slot_id = body.get("slot_id")
    if not new_slot_id:
        return JsonResponse({"error": "slot_id required."}, status=400)

    appt = get_object_or_404(Appointment, pk=appointment_id)

    if appt.status == Appointment.Status.CANCELLED:
        return JsonResponse({"error": "Cannot reschedule a cancelled appointment."}, status=400)

    try:
        with transaction.atomic():
            new_slot = Slot.objects.select_for_update().get(pk=new_slot_id, doctor=appt.doctor)

            if new_slot.end <= timezone.now():
                return JsonResponse({"error": "New slot is in the past."}, status=400)

            already = Appointment.objects.filter(
                slot=new_slot,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).exclude(pk=appt.pk).exists()
            if already:
                return JsonResponse({"error": "New slot is not available."}, status=409)

            # Free old slot
            if appt.slot:
                appt.slot.is_booked = False
                appt.slot.save(update_fields=["is_booked"])

            appt.slot = new_slot
            appt.status = Appointment.Status.CONFIRMED
            appt.save(update_fields=["slot", "status"])

            new_slot.is_booked = True
            new_slot.save(update_fields=["is_booked"])

    except Slot.DoesNotExist:
        return JsonResponse({"error": "New slot not found."}, status=404)

    return JsonResponse({
        "ok": True,
        "appointment_id": appt.id,
        "new_slot_start": new_slot.start.isoformat(),
        "new_slot_end": new_slot.end.isoformat(),
    })


@csrf_exempt
def agent_api_cancel(request, appointment_id):
    """
    PATCH /api/agent/appointments/<id>/cancel/
    Cancels the appointment and frees the slot.
    """
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "PATCH":
        return JsonResponse({"error": "PATCH only."}, status=405)

    appt = get_object_or_404(Appointment, pk=appointment_id)

    if appt.status == Appointment.Status.CANCELLED:
        return JsonResponse({"ok": True, "message": "Already cancelled."})

    appt.status = Appointment.Status.CANCELLED
    if appt.slot:
        appt.slot.is_booked = False
        appt.slot.save(update_fields=["is_booked"])
    appt.save(update_fields=["status"])

    return JsonResponse({"ok": True, "appointment_id": appt.id})


@csrf_exempt
def agent_api_lookup(request):
    """
    GET /api/agent/appointments/?email=X
    Returns the patient's active (pending/confirmed) appointments.
    """
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "GET":
        return JsonResponse({"error": "GET only."}, status=405)

    email = (request.GET.get("email") or "").strip().lower()
    if not email:
        return JsonResponse({"error": "email required."}, status=400)

    patient = User.objects.filter(email__iexact=email, role=User.Role.PATIENT).first()
    if not patient:
        return JsonResponse({"appointments": []})

    appts = (
        Appointment.objects.filter(
            patient=patient,
            status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
        )
        .select_related("doctor", "slot")
        .order_by("slot__start")
    )

    data = [
        {
            "id": a.id,
            "doctor_id": a.doctor.id,
            "doctor_name": a.doctor.get_full_name() or a.doctor.username,
            "status": a.status,
            "reason": a.reason,
            "slot_start": a.slot.start.isoformat() if a.slot else None,
            "slot_end": a.slot.end.isoformat() if a.slot else None,
        }
        for a in appts
    ]

    return JsonResponse({"appointments": data})


@csrf_exempt
def agent_api_patient_log(request):
    """
    GET /api/agent/patient-log/?email=X
    Returns full patient log + visit history for the AI agent.
    """
    if not _agent_auth(request):
        return _agent_forbidden()
    if request.method != "GET":
        return JsonResponse({"error": "GET only."}, status=405)

    email = (request.GET.get("email") or "").strip().lower()
    if not email:
        return JsonResponse({"error": "email required."}, status=400)

    patient = User.objects.filter(email__iexact=email, role=User.Role.PATIENT).first()
    if not patient:
        return JsonResponse({"log": None, "visits": []})

    log = getattr(patient, "patient_log", None)
    if not log:
        return JsonResponse({"log": None, "visits": []})

    visits = [
        {
            "visit_date": v.visit_date.isoformat(),
            "doctor": v.doctor.get_full_name() if v.doctor else "",
            "diagnosis": v.diagnosis,
            "treatment": v.treatment,
            "prescription": v.prescription,
            "follow_up_notes": v.follow_up_notes,
        }
        for v in log.visits.select_related("doctor").order_by("-visit_date")
    ]

    return JsonResponse({
        "log": {
            "blood_type": log.blood_type,
            "allergies": log.allergies,
            "chronic_conditions": log.chronic_conditions,
            "current_medications": log.current_medications,
            "general_notes": log.general_notes,
        },
        "visits": visits,
    })
