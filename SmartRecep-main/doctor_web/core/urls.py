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

    # doctor appointment management (list + accept/decline)
    path("doctor/appointments/", views.doctor_appointments, name="doctor_appointments"),
    path(
        "doctor/appointments/<int:pk>/<str:action>/",
        views.doctor_appointment_action,
        name="doctor_appointment_action",
    ),

    # calendar APIs
    path("api/slots/", views.api_slots, name="api_slots"),
    path("api/book/", views.api_book, name="api_book"),
    path("api/my-appointments/", views.api_my_appointments, name="api_my_appointments"),

    # doctor-only APIs used from FullCalendar modal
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

    # Patient log management (doctor portal)
    path("doctor/patients/", views.doctor_patients_list, name="doctor_patients_list"),
    path("doctor/patients/<int:patient_id>/log/", views.doctor_patient_log_view, name="doctor_patient_log"),
]
