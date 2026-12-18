"""REST API for 48-hour cooperative Squad Boosts."""

import datetime

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Competition, SquadBoost
from .squad_boost import (
    DEFAULT_DURATION_HOURS,
    DEFAULT_MIN_MINUTES,
    DEFAULT_REWARD_POINTS,
    default_boost_config,
    evaluate_squad_boost,
    participant_ids_for,
)


def _enrolled_competition(user, competition_id):
    membership = Competition.objects.filter(
        Q(owner=user) | Q(user=user),
    ).distinct()
    return get_object_or_404(membership, pk=competition_id)


def _parse_int(value, default, *, min_value, max_value, field_name):
    if value is None or value == "":
        return default, None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None, {field_name: "Must be a whole number."}
    if parsed < min_value or parsed > max_value:
        return None, {field_name: f"Must be between {min_value} and {max_value}."}
    return parsed, None


class SquadBoostView(APIView):
    """Fetch active/recent Squad Boosts for a challenge or launch a new 48h quest."""

    permission_classes = [IsAuthenticated]

    def get(self, request, competition_id):
        competition = _enrolled_competition(request.user, competition_id)
        now = timezone.now()
        boosts = list(
            SquadBoost.objects.select_related("competition")
            .filter(competition=competition)
            .order_by("-starts_at", "-id")[:6]
        )

        active_payload = None
        history = []
        has_live_window = False
        for boost in boosts:
            evaluated = evaluate_squad_boost(boost, now=now, viewer=request.user, grant_rewards=True)
            in_window = boost.starts_at <= now <= boost.ends_at
            if in_window or (now < boost.starts_at):
                has_live_window = True
            if active_payload is None and (in_window or (evaluated["unlocked"] and (now - boost.ends_at) <= datetime.timedelta(hours=24))):
                active_payload = evaluated
            else:
                history.append(evaluated)

        defaults = default_boost_config(competition)
        return Response({
            "active": active_payload,
            "history": history[:4],
            "can_launch": not has_live_window,
            "participant_count": defaults["participant_count"],
            "defaults": defaults,
        })

    def post(self, request, competition_id):
        competition = _enrolled_competition(request.user, competition_id)
        now = timezone.now()

        if SquadBoost.objects.filter(competition=competition, ends_at__gte=now).exists():
            return Response(
                {"detail": "A Squad Boost is already running for this challenge."},
                status=status.HTTP_409_CONFLICT,
            )

        defaults = default_boost_config(competition)
        crew_size = max(1, len(participant_ids_for(competition)))

        target_members, err = _parse_int(
            request.data.get("target_members"),
            defaults["target_members"],
            min_value=1,
            max_value=max(crew_size, 50),
            field_name="target_members",
        )
        if err:
            return Response(err, status=status.HTTP_400_BAD_REQUEST)

        min_minutes, err = _parse_int(
            request.data.get("min_minutes"),
            DEFAULT_MIN_MINUTES,
            min_value=5,
            max_value=180,
            field_name="min_minutes",
        )
        if err:
            return Response(err, status=status.HTTP_400_BAD_REQUEST)

        duration_hours, err = _parse_int(
            request.data.get("duration_hours"),
            DEFAULT_DURATION_HOURS,
            min_value=1,
            max_value=168,
            field_name="duration_hours",
        )
        if err:
            return Response(err, status=status.HTTP_400_BAD_REQUEST)

        reward_points, err = _parse_int(
            request.data.get("reward_points"),
            DEFAULT_REWARD_POINTS,
            min_value=0,
            max_value=50,
            field_name="reward_points",
        )
        if err:
            return Response(err, status=status.HTTP_400_BAD_REQUEST)

        raw_shield = request.data.get("reward_shield", True)
        if isinstance(raw_shield, str):
            reward_shield = raw_shield.strip().lower() not in ("0", "false", "no")
        else:
            reward_shield = bool(raw_shield)

        raw_title = str(request.data.get("title") or defaults["title"]).strip()
        title = (raw_title or defaults["title"])[:80]

        boost = SquadBoost.objects.create(
            competition=competition,
            created_by=request.user,
            title=title,
            target_members=target_members,
            min_minutes=min_minutes,
            starts_at=now,
            ends_at=now + datetime.timedelta(hours=duration_hours),
            reward_points=reward_points,
            reward_shield=reward_shield,
        )
        payload = evaluate_squad_boost(boost, now=now, viewer=request.user, grant_rewards=True)
        return Response(payload, status=status.HTTP_201_CREATED)
