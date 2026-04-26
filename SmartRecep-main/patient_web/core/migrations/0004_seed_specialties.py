from django.db import migrations

SPECIALTIES = [
    "Cardiology",
    "Dermatology",
    "ENT (Otolaryngology)",
    "Endocrinology",
    "Family Medicine",
    "Gastroenterology",
    "General Medicine",
    "General Surgery",
    "Hematology",
    "Hepatology",
    "Infectious Diseases",
    "Internal Medicine",
    "Nephrology",
    "Neurology",
    "Neurosurgery",
    "OB/GYN",
    "Oncology",
    "Ophthalmology",
    "Orthopedic Surgery",
    "Pediatrics",
    "Plastic Surgery",
    "Psychiatry",
    "Pulmonology",
    "Rheumatology",
    "Urology",
    "Vascular Surgery",
]


def seed_specialties(apps, schema_editor):
    Specialty = apps.get_model("core", "Specialty")
    for name in SPECIALTIES:
        Specialty.objects.get_or_create(name=name)


def unseed_specialties(apps, schema_editor):
    Specialty = apps.get_model("core", "Specialty")
    Specialty.objects.filter(name__in=SPECIALTIES).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_patientlog_patientvisitentry"),
    ]

    operations = [
        migrations.RunPython(seed_specialties, reverse_code=unseed_specialties),
    ]
