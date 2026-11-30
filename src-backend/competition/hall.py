"""Hall of Roasts: archived challenges and member-only pictures."""

from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from workout_challenge.images import ProtectedMediaRenderer, serve_picture

from .models import Competition

PAGE = 24


def member_competitions(user):
    return Competition.objects.filter(Q(owner=user) | Q(user=user)).distinct()


def challenge_is_over(competition, today=None):
    today = today or timezone.localdate()
    return bool(competition.end_date and competition.end_date < today)


def _standings(competition):
    from .stats import get_competition_stats
    stats = get_competition_stats(competition.id)
    if not isinstance(stats, dict):
        return None, []
    ranked = [
        row for row in (stats.get("leaderboard") or {}).get("individual") or []
        if row.get("rank") is not None
    ]
    ranked.sort(key=lambda row: row.get("rank") or 0)
    brief = [
        {
            "id": row.get("id"),
            "username": row.get("username") or "Athlete",
            "points": row.get("total_capped"),
            "rank": row.get("rank"),
        }
        for row in ranked[:3]
    ]
    return (brief[0] if brief else None), brief


def archive_rows(user):
    from drill_instructor.models import DrillInstructorMessage
    today = timezone.localdate()
    rows = []
    for competition in member_competitions(user).filter(end_date__lt=today).order_by("-end_date", "-id"):
        winner, standings = _standings(competition)
        roasts = DrillInstructorMessage.objects.filter(
            config__competition_id=competition.id,
            user__isnull=True,
        ).exclude(image="").exclude(image__isnull=True).count()
        rows.append({
            "id": competition.id,
            "name": competition.name,
            "start_date": competition.start_date.isoformat(),
            "end_date": competition.end_date.isoformat(),
            "start_date_fmt": competition.start_date_fmt,
            "end_date_fmt": competition.end_date_fmt,
            "winner": winner,
            "standings": standings,
            "roast_count": roasts,
        })
    return rows


def _photo(kind, pk, competition, created_at, caption, label):
    return {
        "kind": kind,
        "id": pk,
        "competition_id": competition.id,
        "competition_name": competition.name,
        "created_at": created_at.isoformat(),
        "caption": (caption or "")[:180],
        "label": label,
        "url": f"/api/hall/photos/{kind}/{pk}/",
    }


def visible_photos(user):
    """Every picture from challenges this user joined, newest first.

    A split card and a Sambuca photo stay private to the people who
    could already open them. Everyone else in the challenge still sees
    the hut postcard, the coronation, activity photos, and coach edits.
    """
    from competition.models import SambucaEntry, SkiPhotoCard
    from drill_instructor.models import DrillInstructorMessage, LegendEcho

    ids = set(member_competitions(user).values_list("pk", flat=True))
    items = []
    messages = (
        DrillInstructorMessage.objects.filter(config__competition_id__in=ids)
        .exclude(image="")
        .exclude(image__isnull=True)
        .select_related("config__competition")
        .order_by("-posted_at", "-id")[:400]
    )
    for message in messages:
        items.append(_photo(
            "message", message.id, message.config.competition, message.posted_at,
            message.body, "Coach edit" if message.user_id is None else "Activity photo",
        ))
    cards = (
        SkiPhotoCard.objects.filter(campaign__competition_id__in=ids)
        .select_related("campaign__competition", "user")
        .prefetch_related("subjects")
    )
    for card in cards:
        if card.kind == "split":
            allowed = {card.user_id} | {person.id for person in card.subjects.all()}
            if user.id not in allowed:
                continue
        if not (card.result or card.source):
            continue
        label = {"hut": "Hut postcard", "split": "Slope / evening", "coronation": "Coronation"}.get(card.kind, "Ski photo")
        items.append(_photo(
            "ski", card.id, card.campaign.competition, card.created_at, card.body, label,
        ))
    sips = (
        SambucaEntry.objects.filter(campaign__competition_id__in=ids, user=user)
        .exclude(photo="")
        .exclude(photo__isnull=True)
        .select_related("campaign__competition")
    )
    for sip in sips:
        items.append(_photo(
            "sip", sip.id, sip.campaign.competition, sip.logged_at, "", "Sambuca photo",
        ))
    echoes = (
        LegendEcho.objects.filter(config__competition_id__in=ids)
        .exclude(image="")
        .exclude(image__isnull=True)
        .select_related("config__competition")
    )
    for echo in echoes:
        when = echo.last_claimed_at or echo.created_at
        items.append(_photo(
            "echo", echo.id, echo.config.competition, when, echo.title, "Echo",
        ))
    items.sort(key=lambda row: row["created_at"], reverse=True)
    return items


def _file_for(user, kind, pk):
    from competition.models import SambucaEntry, SkiPhotoCard
    from drill_instructor.models import DrillInstructorMessage, LegendEcho

    ids = set(member_competitions(user).values_list("pk", flat=True))
    if kind == "message":
        message = (
            DrillInstructorMessage.objects.filter(pk=pk, config__competition_id__in=ids)
            .first()
        )
        return message.image if message else None
    if kind == "ski":
        card = (
            SkiPhotoCard.objects.filter(pk=pk, campaign__competition_id__in=ids)
            .prefetch_related("subjects")
            .first()
        )
        if card is None:
            return None
        if card.kind == "split":
            allowed = {card.user_id} | {person.id for person in card.subjects.all()}
            if user.id not in allowed:
                return None
        return card.result or card.source
    if kind == "sip":
        sip = SambucaEntry.objects.filter(pk=pk, user=user, campaign__competition_id__in=ids).first()
        return sip.photo if sip else None
    if kind == "echo":
        echo = LegendEcho.objects.filter(pk=pk, config__competition_id__in=ids).first()
        return echo.image if echo else None
    return None


class HallArchiveView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"challenges": archive_rows(request.user)})


class HallPhotoListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            offset = max(0, int(request.query_params.get("offset") or 0))
        except (TypeError, ValueError):
            offset = 0
        try:
            limit = max(1, min(int(request.query_params.get("limit") or PAGE), 60))
        except (TypeError, ValueError):
            limit = PAGE
        competition_id = request.query_params.get("competition")
        photos = visible_photos(request.user)
        if competition_id:
            try:
                competition_id = int(competition_id)
            except (TypeError, ValueError):
                raise Http404 from None
            if not member_competitions(request.user).filter(pk=competition_id).exists():
                raise Http404
            photos = [row for row in photos if row["competition_id"] == competition_id]
        page = photos[offset:offset + limit]
        return Response({
            "count": len(photos),
            "offset": offset,
            "results": page,
            "next_offset": offset + limit if offset + limit < len(photos) else None,
        })


class HallPhotoFileView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [JSONRenderer, ProtectedMediaRenderer]

    def get(self, request, kind, pk):
        picture = _file_for(request.user, kind, pk)
        if not picture:
            raise Http404
        size = request.query_params.get("size")
        if size not in ("card", "avatar"):
            size = None
        return serve_picture(picture, request=request, size=size)
