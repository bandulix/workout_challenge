"""48-hour cooperative Squad Boost evaluation, reward granting, and serialization."""

import datetime

from django.db import transaction
from django.utils import timezone

from workouts.models import Workout

from .models import SquadBoost
from .scorer import grant_squad_boost_bonus


DEFAULT_DURATION_HOURS = 48
DEFAULT_MIN_MINUTES = 20
DEFAULT_REWARD_POINTS = 15


def participant_ids_for(competition) -> list[int]:
    """Return sorted unique user IDs participating in ``competition`` (including owner)."""
    ids = set(competition.user.values_list("id", flat=True))
    if competition.owner_id:
        ids.add(competition.owner_id)
    return sorted(ids)


def default_boost_config(competition) -> dict:
    """Sensible defaults when launching a new 48h Squad Boost."""
    members = participant_ids_for(competition)
    crew_size = max(1, len(members))
    target = min(3, crew_size) if crew_size >= 2 else 1
    return {
        "title": "48h Squad Boost",
        "target_members": target,
        "min_minutes": DEFAULT_MIN_MINUTES,
        "duration_hours": DEFAULT_DURATION_HOURS,
        "reward_points": DEFAULT_REWARD_POINTS,
        "reward_shield": True,
        "participant_count": crew_size,
    }


def _qualifying_workouts_by_user(boost: SquadBoost, member_ids: list[int]) -> list[Workout]:
    """Return earliest qualifying workout per distinct crew member inside the boost window."""
    if not member_ids:
        return []
    min_duration = datetime.timedelta(minutes=int(boost.min_minutes))
    qs = (
        Workout.objects.filter(
            user_id__in=member_ids,
            start_datetime__gte=boost.starts_at,
            start_datetime__lte=boost.ends_at,
            duration__gte=min_duration,
        )
        .exclude(sport_type="Steps")
        .select_related("user")
        .order_by("start_datetime", "id")
    )
    seen = set()
    chosen = []
    for workout in qs:
        if workout.user_id in seen:
            continue
        seen.add(workout.user_id)
        chosen.append(workout)
    return chosen


def _avatar_url(user) -> str | None:
    if getattr(user, "profile_picture", None):
        return f"/api/user/{user.pk}/picture/"
    return None


def evaluate_squad_boost(boost: SquadBoost, *, now=None, viewer=None, grant_rewards: bool = True) -> dict:
    """Evaluate a SquadBoost against qualifying workouts and optionally unlock/grant rewards."""
    now = now or timezone.now()
    competition = boost.competition
    member_ids = participant_ids_for(competition)
    qualifying = _qualifying_workouts_by_user(boost, member_ids)
    completed_count = len(qualifying)
    target = max(1, int(boost.target_members))
    unlocked = completed_count >= target or boost.unlocked_at is not None

    if grant_rewards and completed_count >= target:
        with transaction.atomic():
            locked = SquadBoost.objects.select_for_update().get(pk=boost.pk)
            if locked.unlocked_at is None:
                locked.unlocked_at = now
                locked.save(update_fields=["unlocked_at"])
                boost.unlocked_at = now
            if locked.reward_points > 0:
                for workout in qualifying:
                    grant_squad_boost_bonus(workout, competition, locked.reward_points, locked.pk)

    if unlocked:
        status = "unlocked"
    elif now < boost.starts_at:
        status = "upcoming"
    elif now <= boost.ends_at:
        status = "active"
    else:
        status = "expired"

    seconds_remaining = max(0, int((boost.ends_at - now).total_seconds())) if now < boost.ends_at else 0
    progress_percent = min(100, round((completed_count / target) * 100))
    viewer_id = getattr(viewer, "pk", None)

    members_payload = []
    for workout in qualifying:
        athlete = workout.user
        display_name = (athlete.first_name or athlete.username or "Athlete").strip()
        members_payload.append({
            "id": athlete.pk,
            "first_name": athlete.first_name or display_name,
            "username": athlete.username or display_name,
            "profile_picture": _avatar_url(athlete),
            "workout_id": workout.pk,
            "sport_type": workout.sport_type,
            "minutes": round(workout.duration.total_seconds() / 60),
            "completed_at": workout.start_datetime.isoformat(),
            "is_you": viewer_id is not None and athlete.pk == viewer_id,
        })

    return {
        "id": boost.pk,
        "competition_id": competition.pk,
        "competition_name": competition.name,
        "title": boost.title,
        "status": status,
        "target_members": target,
        "min_minutes": int(boost.min_minutes),
        "starts_at": boost.starts_at.isoformat(),
        "ends_at": boost.ends_at.isoformat(),
        "reward_points": int(boost.reward_points),
        "reward_shield": bool(boost.reward_shield),
        "unlocked": unlocked,
        "unlocked_at": boost.unlocked_at.isoformat() if boost.unlocked_at else None,
        "completed_count": completed_count,
        "remaining_members": max(0, target - completed_count),
        "progress_percent": progress_percent,
        "seconds_remaining": seconds_remaining,
        "participant_count": len(member_ids),
        "user_completed": any(item["is_you"] for item in members_payload),
        "completed_members": members_payload,
    }


def evaluate_active_boosts_for_workout(workout: Workout) -> None:
    """Trigger Squad Boost unlock & reward check when a qualifying workout is scored."""
    if workout is None or workout.user_id is None or workout.sport_type == "Steps":
        return
    if workout.start_datetime is None or workout.duration is None:
        return
    minutes = workout.duration.total_seconds() / 60
    if minutes < 1:
        return
    comp_ids = list(workout.user.my_competitions.values_list("id", flat=True))
    if not comp_ids:
        return
    boosts = SquadBoost.objects.select_related("competition").filter(
        competition_id__in=comp_ids,
        starts_at__lte=workout.start_datetime,
        ends_at__gte=workout.start_datetime,
        min_minutes__lte=int(minutes),
    )
    for boost in boosts:
        evaluate_squad_boost(boost, grant_rewards=True)
