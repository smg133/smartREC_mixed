from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User, Slot, Appointment
@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("Role", {"fields": ("role",)}),)
    list_display = ("username","email","first_name","last_name","role","is_staff")
@admin.register(Slot)
class SlotAdmin(admin.ModelAdmin):
    list_display = ("doctor","start","end","is_booked"); list_filter=("doctor","is_booked")
@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("doctor","patient","status","price_due","created_at"); list_filter=("status","doctor")


from django.contrib import admin
from .models import Specialty, DoctorProfile

@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)

@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ("user",)
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
    filter_horizontal = ("specialties",)
