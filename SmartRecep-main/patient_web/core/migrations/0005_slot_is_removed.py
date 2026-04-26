from django.db import migrations, models


def add_column_if_not_exists(apps, schema_editor):
    schema_editor.execute(
        """
        ALTER TABLE core_slot
        ADD COLUMN IF NOT EXISTS is_removed boolean NOT NULL DEFAULT false
        """
    )


def remove_column(apps, schema_editor):
    schema_editor.execute("ALTER TABLE core_slot DROP COLUMN IF EXISTS is_removed")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_seed_specialties"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(add_column_if_not_exists, reverse_code=remove_column),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="slot",
                    name="is_removed",
                    field=models.BooleanField(default=False),
                ),
            ],
        ),
    ]
