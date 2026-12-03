"""Turn off beat rows for features that no longer run.

Tables and stored photos stay. The tasks themselves return immediately
if an old row still fires before this migration is applied.
"""

from django.db import migrations


RETIRED = (
    "duel_settle",
    "drill_instructor_daily_order",
    "drill_instructor_close_order",
)


def disable_retired(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name__in=RETIRED).update(enabled=False)


def enable_retired(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name__in=RETIRED).update(enabled=True)


class Migration(migrations.Migration):

    dependencies = [
        ("competition", "0016_yellow_card"),
        ("drill_instructor", "0041_meter_kind"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(disable_retired, enable_retired),
    ]
