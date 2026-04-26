from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_view, name="register"),

    # doctor dashboards
    path("doctor/", views.doctor_dashboard, name="doctor_dashboard"),
    path("profile/", views.profile_view, name="doctor_profile"),
    path("profile/edit/", views.doctor_profile_edit, name="doctor_profile_edit"),

    # patient dashboard
    path("patient/", views.patient_dashboard, name="patient_dashboard"),

    # directories
    path("doctors/", views.doctors_list, name="doctors_list"),
    path("appointments/", views.patient_appointments, name="patient_appointments"),

    # doctor appointment management (old list & action view)
    path("doctor/appointments/", views.doctor_appointments, name="doctor_appointments"),
    path(
        "doctor/appointments/<int:pk>/<str:action>/",
        views.doctor_appointment_action,
        name="doctor_appointment_action",
    ),

    # calendar API (existing)
    path("api/slots/", views.api_slots, name="api_slots"),
    path("api/book/", views.api_book, name="api_book"),
    path("api/my-appointments/", views.api_my_appointments, name="api_my_appointments"),

    # NEW: doctor-only APIs for deleting free slots / cancelling appointments
    path(
        "api/doctor/slot/<int:slot_id>/delete/",
        views.api_doctor_delete_slot,
        name="api_doctor_delete_slot",
    ),
    path(
        "api/doctor/appointment/<int:appointment_id>/cancel/",
        views.api_doctor_cancel_appointment,
        name="api_doctor_cancel_appointment",
    ),

    # Patient log (patient portal)
    path("my-log/", views.patient_log_view, name="patient_log"),

    # Patient log (doctor portal — also registered here since shared views.py)
    path("doctor/patients/", views.doctor_patients_list, name="doctor_patients_list"),
    path("doctor/patients/<int:patient_id>/log/", views.doctor_patient_log_view, name="doctor_patient_log"),

    # AI Agent REST API (token-authenticated, no session/CSRF needed)
    path("api/agent/doctors/", views.agent_api_doctors, name="agent_api_doctors"),
    path("api/agent/slots/", views.agent_api_slots, name="agent_api_slots"),
    path("api/agent/book/", views.agent_api_book, name="agent_api_book"),
    path("api/agent/appointments/", views.agent_api_lookup, name="agent_api_lookup"),
    path("api/agent/appointments/<int:appointment_id>/reschedule/", views.agent_api_reschedule, name="agent_api_reschedule"),
    path("api/agent/appointments/<int:appointment_id>/cancel/", views.agent_api_cancel, name="agent_api_cancel"),
    path("api/agent/patient-log/", views.agent_api_patient_log, name="agent_api_patient_log"),
]
