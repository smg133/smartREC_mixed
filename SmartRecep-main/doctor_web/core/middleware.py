import os
from django.contrib.auth import login, get_user_model
from django.utils.deprecation import MiddlewareMixin

class DevAutoLoginMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if os.getenv("DEBUG", "1") != "1":
            return
        if os.getenv("AUTO_LOGIN") != "1":
            return
        if request.user.is_authenticated:
            return

        User = get_user_model()
        # doctor auto-user
        username, email, first, last, role = "drsmith", "drsmith@example.com", "John", "Smith", "DOCTOR"
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={"email": email, "first_name": first, "last_name": last, "role": role}
        )
        if user.role != role:
            user.role = role
            user.save(update_fields=["role"])
        login(request, user)
