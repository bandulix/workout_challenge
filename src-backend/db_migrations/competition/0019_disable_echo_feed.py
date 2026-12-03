"""Turn off the echo-window beat. Echo rows stay; the feed no longer hears them."""

from django.db import migrations


def disable_echo_windows(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name="drill_instructor_echo_windows").update(enabled=False)


def enable_echo_windows(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(name="drill_instructor_echo_windows").update(enabled=True)


class Migration(migrations.Migration):

    dependencies = [
        ("competition", "0018_crown_feed_post"),
        ("drill_instructor", "0041_meter_kind"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(disable_echo_windows, enable_echo_windows),
    ]
