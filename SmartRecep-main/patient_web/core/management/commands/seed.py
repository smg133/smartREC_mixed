from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
class Command(BaseCommand):
    help = "Seed demo users: doctor drsmith and patient alice (password: pass1234)"
    def handle(self, *args, **kwargs):
        User = get_user_model()
        if not User.objects.filter(username="drsmith").exists():
            User.objects.create_user(username="drsmith", email="drsmith@example.com",
                                     password="pass1234", first_name="John", last_name="Smith", role="DOCTOR")
            self.stdout.write(self.style.SUCCESS("Created doctor drsmith / pass1234"))
        if not User.objects.filter(username="alice").exists():
            User.objects.create_user(username="alice", email="alice@example.com",
                                     password="pass1234", first_name="Alice", last_name="Doe", role="PATIENT")
            self.stdout.write(self.style.SUCCESS("Created patient alice / pass1234"))
        self.stdout.write(self.style.SUCCESS("Done."))
