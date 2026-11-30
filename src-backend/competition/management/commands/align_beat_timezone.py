from django.conf import settings
from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule


class Command(BaseCommand):
    help = "Point every beat crontab at the site TIME_ZONE this process booted with."

    def handle(self, *args, **options):
        zone = settings.TIME_ZONE
        # The clock lives on the crontab, not the task. Interval jobs follow
        # CELERY_TIMEZONE, which is the same setting, at runtime.
        updated = CrontabSchedule.objects.exclude(timezone=zone).update(timezone=zone)
        self.stdout.write(f"aligned {updated} beat crontabs to {zone}")
