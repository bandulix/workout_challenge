"""Ski week HTTP API: resort list, home payload, Sambuca counter, snow."""

import logging

from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from workout_challenge.images import (
    ProtectedMediaRenderer,
    empty_picture_response,
    serve_picture,
    validate_and_reencode_image,
)

logger = logging.getLogger(__name__)

from .models import Competition, SambucaEntry
from .resorts import public_resort_list
from .skiweek import (
    KIND_SAMBUCA,
    SkiWeekError,
    build_payload,
    log_sip,
    undo_last_sip,
    weather_for_campaign,
)


def _member_competition(request, competition_id):
    membership = Competition.objects.filter(
        Q(owner=request.user) | Q(user=request.user),
    ).distinct()
    return get_object_or_404(membership, pk=competition_id)


def _campaign_or_disabled(competition):
    campaign = getattr(competition, "skiweek", None)
    if campaign is None or not campaign.enabled:
        return None
    return campaign


def _limited(user_id, bucket, limit, window):
    """True when this user is over the bucket. Fail open if the cache is down."""
    from django.core.cache import cache
    key = f"skiweek-rate:{bucket}:{user_id}"
    try:
        if cache.add(key, 1, window):
            return False
        return cache.incr(key) > limit
    except Exception:
        return False


def _error(exc: SkiWeekError):
    body = {"detail": str(exc), "code": exc.code, **exc.extra}
    return Response(body, status=exc.status)


# Fixed sentences. A card error must not send str(exc) to the client.
_YELLOW_DETAIL = {
    "not_member": "Join the challenge before using a yellow card.",
    "missing": "That is not on this ski week.",
    "not_sambuca": "Only a Sambuca can be carded.",
    "self": "You can't card your own Sambuca.",
    "exists": "That Sambuca already has a card.",
    "reason": "Keep the reason short.",
    "closed": "That card is already closed.",
    "accused": "You can't acknowledge a card against yourself.",
    "voted": "You already acknowledged this card.",
}


def _yellow_error(exc: SkiWeekError):
    code = exc.code if exc.code in _YELLOW_DETAIL else "invalid"
    return Response(
        {"detail": _YELLOW_DETAIL.get(code, "That could not be saved."), "code": code},
        status=exc.status,
    )


class SkiWeekResortListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"resorts": public_resort_list()})


class SkiWeekView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, competition_id):
        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"enabled": False})
        return Response(build_payload(campaign, request.user))


class SkiWeekWeatherView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, competition_id):
        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"available": False, "enabled": False})
        payload = weather_for_campaign(campaign)
        payload["resort"] = campaign.resort_name
        return Response(payload)


class SkiWeekSipView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request, competition_id):
        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        if _limited(request.user.id, "sip", 30, 600):
            return Response({"detail": "Too many logs. Try again in a few minutes.", "code": "rate"}, status=429)
        photo = None
        if request.FILES.get("photo") is not None:
            try:
                photo = validate_and_reencode_image(request.FILES["photo"], field="photo")
            except Exception as exc:
                detail = getattr(exc, "detail", None) or "That photo could not be saved."
                return Response({"photo": detail}, status=400)
        try:
            amount = int(request.data.get("amount") or 1)
        except (TypeError, ValueError):
            return Response({"amount": "Amount must be 1, 2, or 3."}, status=400)
        confirm = str(request.data.get("confirm") or "").lower() in ("1", "true", "yes")
        try:
            entry = log_sip(
                campaign,
                request.user,
                amount=amount,
                kind=(request.data.get("kind") or KIND_SAMBUCA),
                confirm=confirm,
                photo=photo,
            )
        except SkiWeekError as exc:
            return _error(exc)
        return Response(build_payload(campaign, request.user), status=201)

    def delete(self, request, competition_id):
        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        kind = request.query_params.get("kind") or request.data.get("kind") or KIND_SAMBUCA
        try:
            undo_last_sip(campaign, request.user, kind=kind)
        except SkiWeekError as exc:
            return _error(exc)
        return Response(build_payload(campaign, request.user))


class SkiWeekSipPhotoView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [JSONRenderer, ProtectedMediaRenderer]

    def get(self, request, competition_id, entry_id):
        competition = _member_competition(request, competition_id)
        entry = get_object_or_404(
            SambucaEntry.objects.filter(campaign__competition=competition, user=request.user),
            pk=entry_id,
        )
        if not entry.photo:
            return empty_picture_response()
        try:
            return serve_picture(entry.photo, request=request, size=_picture_size(request))
        except Exception:
            logger.warning("Ski sip photo %s could not be served", entry_id, exc_info=True)
            return empty_picture_response()


class SkiWeekCardView(APIView):
    """Create a hut postcard or a slope/evening split, or a coronation selfie."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, competition_id):
        from .models import SambucaCrown
        from .ski_photos import SkiPhotoError, create_card

        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        if _limited(request.user.id, "card", 12, 3600):
            return Response({"detail": "Too many photos today.", "code": "rate"}, status=429)
        kind = request.data.get("kind") or ""
        uploads = []
        for key in ("image", "image_b"):
            raw = request.FILES.get(key)
            if raw is None:
                continue
            try:
                uploads.append(validate_and_reencode_image(raw))
            except Exception as exc:
                detail = getattr(exc, "detail", None) or "That photo could not be saved."
                return Response({"image": detail, "code": "bad_image"}, status=400)
        users = [request.user]
        if kind == "coronation":
            worn = SambucaCrown.objects.filter(
                settlement__campaign=campaign, user=request.user,
            ).select_related("settlement").order_by("-settlement__resort_day").first()
            if worn is None:
                return Response({"detail": "Only a champ can add a coronation selfie.", "code": "not_champ"}, status=403)
            users = [crown.user for crown in worn.settlement.crowns.select_related("user")]
            day = worn.settlement.resort_day
        else:
            day = None
        try:
            create_card(campaign, kind, users, uploads, day=day)
        except SkiPhotoError as exc:
            status = 409 if exc.code == "already" else 400
            return Response({"detail": exc.code, "code": exc.code}, status=status)
        except Exception:
            logger.exception("Ski card save failed")
            return Response(
                {"detail": "That photo could not be saved.", "code": "save_failed"},
                status=500,
            )
        try:
            payload = build_payload(campaign, request.user)
        except Exception:
            # The photo is already stored. A broken home payload must not
            # turn the upload into a failure the client has to retry.
            logger.exception("Ski week payload failed after a photo save")
            payload = {"enabled": True, "cards": {"coronation": None, "huts": [], "split": None}}
        return Response(payload, status=201)


def _picture_size(request):
    size = request.query_params.get("size")
    return size if size in ("card", "avatar") else None


class SkiWeekCardImageView(APIView):
    permission_classes = [IsAuthenticated]
    renderer_classes = [JSONRenderer, ProtectedMediaRenderer]

    def get(self, request, competition_id, card_id):
        from .models import SkiPhotoCard

        competition = _member_competition(request, competition_id)
        card = get_object_or_404(
            SkiPhotoCard.objects.filter(campaign__competition=competition).prefetch_related("subjects"),
            pk=card_id,
        )
        which = request.query_params.get("which")
        if card.kind == "split" and card.user_id != request.user.id:
            raise Http404
        if which in ("source", "source_b") and card.user_id != request.user.id:
            if not card.subjects.filter(pk=request.user.id).exists():
                raise Http404
        picture = card.source if which == "source" or not card.result else card.result
        if which == "source_b":
            picture = card.source_b
        if not picture:
            return empty_picture_response()
        try:
            return serve_picture(picture, request=request, size=_picture_size(request))
        except Exception:
            logger.warning("Ski card image %s could not be served", card_id, exc_info=True)
            return empty_picture_response()


class SkiWeekMeterView(APIView):
    """Share a joke après-meter line. The body is text only. No audio."""

    permission_classes = [IsAuthenticated]

    def post(self, request, competition_id):
        from .breath_meter import MeterError, post_meter

        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        if _limited(request.user.id, "meter", 8, 3600):
            return Response({"detail": "Enough readings for now.", "code": "rate"}, status=429)
        try:
            message = post_meter(
                campaign,
                request.user,
                request.data.get("reading"),
                request.data.get("verdict"),
                request.data.get("lang"),
            )
        except MeterError as exc:
            if exc.code == "no coach":
                return Response({"detail": "That reading could not be shared.", "code": "no coach"}, status=409)
            if exc.code == "banned":
                return Response({"detail": "That reading could not be shared.", "code": "banned"}, status=400)
            if exc.code == "bad reading":
                return Response({"detail": "That reading could not be shared.", "code": "bad reading"}, status=400)
            return Response({"detail": "That reading could not be shared.", "code": "unknown verdict"}, status=400)
        return Response({"id": message.id}, status=201)


class SkiWeekYellowCardView(APIView):
    """Raise a yellow card on someone else's Sambuca log."""

    permission_classes = [IsAuthenticated]

    def post(self, request, competition_id, entry_id):
        from .yellow_card import raise_card

        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        if _limited(request.user.id, "yellow", 20, 600):
            return Response({"detail": "Too many cards. Try again in a few minutes.", "code": "rate"}, status=429)
        try:
            raise_card(campaign, request.user, entry_id, reason=request.data.get("reason") or "")
        except SkiWeekError as exc:
            return _yellow_error(exc)
        return Response(build_payload(campaign, request.user), status=201)


class SkiWeekYellowAckView(APIView):
    """Acknowledge an open yellow card. Half the base, rounded up, upholds it."""

    permission_classes = [IsAuthenticated]

    def post(self, request, competition_id, card_id):
        from .yellow_card import acknowledge

        competition = _member_competition(request, competition_id)
        campaign = _campaign_or_disabled(competition)
        if campaign is None:
            return Response({"detail": "This challenge has no ski week."}, status=404)
        try:
            acknowledge(campaign, request.user, card_id)
        except SkiWeekError as exc:
            return _yellow_error(exc)
        return Response(build_payload(campaign, request.user))
