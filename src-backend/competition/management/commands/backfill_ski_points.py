from django.core.management.base import BaseCommand

from competition.models import Points, SkiWeekCampaign
from competition.scorer import (
    _resync_workout_competition_points,
    competition_covers_workout,
    trigger_recalc_points,
)
from workouts.models import Workout


class Command(BaseCommand):
    help = (
        "Add missing points for ski-week activities that were saved with none. "
        "Rows that already exist are left as they are, including caps."
    )

    def add_arguments(self, parser):
        parser.add_argument("--competition", type=int, help="Limit to one competition id")

    def handle(self, *args, **options):
        campaigns = SkiWeekCampaign.objects.filter(enabled=True).select_related("competition")
        if options.get("competition"):
            campaigns = campaigns.filter(competition_id=options["competition"])
        added = 0
        seen = 0
        for campaign in campaigns:
            competition = campaign.competition
            member_ids = list(competition.user.values_list("pk", flat=True))
            workouts = Workout.objects.filter(user_id__in=member_ids).select_related("user")
            for workout in workouts:
                if not competition_covers_workout(competition, workout.start_datetime):
                    continue
                seen += 1
                before = Points.objects.filter(
                    workout=workout, goal__competition=competition,
                ).count()
                _resync_workout_competition_points(workout)
                after = Points.objects.filter(
                    workout=workout, goal__competition=competition,
                ).count()
                added += max(0, after - before)
        if added:
            trigger_recalc_points()
        self.stdout.write(self.style.SUCCESS(
            f"Checked {seen} ski-week activity(ies); added {added} point row(s)."
        ))
