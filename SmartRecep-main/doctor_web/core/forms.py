from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import DoctorProfile, Specialty

User = get_user_model()


class SimpleLoginForm(forms.Form):
    login = forms.CharField(
        label="Username or Email",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )


class DoctorRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    bio = forms.CharField(
        label="Short description / bio",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )
    specialties = forms.ModelMultipleChoiceField(
        queryset=Specialty.objects.all().order_by("name"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "last_name", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"].split("@")[0]
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.role = User.Role.DOCTOR

        if commit:
            user.save()

            bio = self.cleaned_data.get("bio", "")
            specialties = self.cleaned_data.get("specialties")

            profile, _ = DoctorProfile.objects.get_or_create(user=user)
            profile.bio = bio
            profile.save()

            if specialties is not None:
                profile.specialties.set(specialties)

        return user


class DoctorProfileForm(forms.ModelForm):
    class Meta:
        model = DoctorProfile
        fields = ["specialties", "bio"]
        widgets = {
            "specialties": forms.CheckboxSelectMultiple(
                attrs={
                    "class": "space-y-1 text-sm text-slate-700",
                }
            ),
            "bio": forms.Textarea(
                attrs={
                    "rows": 5,
                    "class": (
                        "w-full rounded-lg border-slate-300 text-sm "
                        "focus:ring-indigo-500 focus:border-indigo-500"
                    ),
                    "placeholder": (
                        "Example: years of experience, typical patients, "
                        "languages, etc."
                    ),
                }
            ),
        }