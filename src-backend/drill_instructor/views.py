import datetime
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, IntegerField, Max, OuterRef, Prefetch, ProtectedError, Q, Subquery
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from workout_challenge.images import (
    ProtectedMediaRenderer,
    empty_picture_response,
    serve_picture,
)
from .llm_client import read_cached_capabilities
from competition.models import Competition, Points
from .models import (
    ACTIVITY_REACT_EMOJIS,
    DrillInstructorActivityReact,
    DrillInstructorConfig,
    DrillInstructorMessage,
    DrillInstructorPersona,
    DrillInstructorPersonaVote,
    DrillInstructorPhotoVote,
    LegendEcho,
)
from .serializers import (
    DrillInstructorConfigSerializer,
    DrillInstructorMessageSerializer,
    DrillInstructorPersonaSerializer,
    DrillInstructorReplySerializer,
    LegendEchoSerializer,
    RoastCardSerializer,
    activity_reacts_payload,
)

logger = logging.getLogger(__name__)


def _thread_url(message):
    """Deep link to the feed card for this thread (push tap / share)."""
    root_id = message.parent_id or message.pk
    cid = message.config.competition_id
    return f"/competition/{cid}?tab=feed&reply={root_id}"


def _notify_reply_audience(reply):
    """Push the post owner and any uniquely @mentioned teammate (#12)."""
    try:
        from push_notifications.sender import send_push_to_user
    except ImportError:
        return
    root = reply.parent
    if root is None or reply.user_id is None:
        return
    author = reply.user
    competition = root.config.competition
    url = _thread_url(root)
    recipients = {}

    owner_id = getattr(getattr(root, "workout", None), "user_id", None) or root.user_id
    if owner_id and owner_id != author.id:
        owner = getattr(getattr(root, "workout", None), "user", None) or root.user
        if owner is not None:
            recipients[owner.id] = ("comment", owner)

    import re
    names = [n.lower() for n in re.findall(r"@([\w-]+)", reply.body or "", flags=re.UNICODE)]
    if names:
        by_username = {}
        by_first = {}
        people = list(competition.user.all())
        if competition.owner_id:
            people.append(competition.owner)
        seen = set()
        for user in people:
            if user.id in seen:
                continue
            seen.add(user.id)
            un = (user.username or "").strip().lower()
            fn = (user.first_name or "").strip().lower()
            if un:
                by_username.setdefault(un, []).append(user)
            if fn:
                by_first.setdefault(fn, []).append(user)
        for name in names:
            um = by_username.get(name) or []
            if len(um) == 1 and um[0].id != author.id:
                recipients[um[0].id] = ("mention", um[0])
                continue
            fm = by_first.get(name) or []
            if len(fm) == 1 and fm[0].id != author.id and name not in by_username:
                recipients[fm[0].id] = ("mention", fm[0])

    who = author.first_name or author.username or "Someone"
    snippet = " ".join((reply.body or "").split())[:140]
    for kind, user in recipients.values():
        title = f"{who} mentioned you" if kind == "mention" else f"{who} commented on your post"
        try:
            send_push_to_user(
                user,
                title=title,
                body=snippet or title,
                url=url,
                badge="/icon-badge.png",
                tag=f"social-{root.pk}-{user.pk}",
            )
        except Exception:  # noqa: BLE001 - never fail the reply
            logger.warning("Social push failed for user %s on reply %s", user.pk, reply.pk, exc_info=True)


def _competition_member(user, fk="config__competition_id"):
    """Exists() subquery: owner or M2M participant, no JOIN/distinct."""
    return Exists(
        Competition.objects.filter(pk=OuterRef(fk)).filter(Q(owner=user) | Q(user=user))
    )


def _roast_react_count():
    """Annotation: emoji reactions on the thread a roast belongs to.

    Stamps only exist on activity thread ROOTS; the roast is a child
    (activity-thread roast) or grandchild (roast of a photo reply), so
    the root is ``parent.parent_id`` when set, else ``parent_id``.
    """
    return Coalesce(
        Subquery(
            DrillInstructorActivityReact.objects
            .filter(message_id=Coalesce(OuterRef("parent__parent_id"), OuterRef("parent_id")))
            .values("message_id")
            .annotate(n=Count("pk"))
            .values("n"),
            output_field=IntegerField(),
        ),
        0,
    )


class DrillInstructorPersonaViewSet(viewsets.ModelViewSet):
    """Persona library.

    Staff can create, edit and delete every roaster (built-in or
    someone else's). Everyone else may only create/edit/delete the
    ones they made. List for regular users is built-ins plus theirs.
    """

    serializer_class = DrillInstructorPersonaSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = DrillInstructorPersona.objects.all()
        user = self.request.user
        if not user.is_authenticated:
            return qs.none()
        if user.is_staff or user.is_superuser:
            return qs.order_by("name")
        # List is the pickable library (built-ins + yours). Retrieve and
        # picture also allow a custom coach assigned to a challenge the
        # caller is in, plus custom coaches created by teammates (the
        # weekly ballot lists those, and fetching their portraits as
        # 404 used to CrowdSec-ban the voter).
        #
        # Assigned coaches go in via pk__in, not a JOIN on this queryset:
        # ``filter(Q(is_builtin=True) | Q(competitions__...))`` INNER
        # JOINs configs and drops built-ins that are not assigned, so
        # PATCH/DELETE on a stock coach 404'd instead of 403.
        visible = Q(is_builtin=True) | Q(created_by=user)
        shared = Competition.objects.filter(Q(owner=user) | Q(user=user))
        teammate_ids = set(shared.values_list("owner_id", flat=True))
        teammate_ids.update(shared.values_list("user", flat=True))
        teammate_ids.discard(None)
        teammate_ids.discard(user.id)
        # Released coaches from people you train with, so another group's
        # owner can pick them (#16).
        visible |= Q(is_shared=True, created_by_id__in=teammate_ids)
        if self.action != "list":
            assigned = DrillInstructorPersona.objects.filter(
                competitions__competition__in=shared
            ).values("pk")
            visible |= Q(pk__in=assigned) | Q(created_by_id__in=teammate_ids)
        return qs.filter(visible).distinct().select_related("created_by").order_by("name")

    def _may_write(self, persona):
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return True
        if persona.is_builtin:
            return False
        return persona.created_by_id == user.id

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, is_builtin=False)

    def perform_update(self, serializer):
        if not self._may_write(serializer.instance):
            raise PermissionDenied("You can only edit a roaster you created.")
        serializer.save()

    def perform_destroy(self, instance):
        if not self._may_write(instance):
            raise PermissionDenied("You can only delete a roaster you created.")
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                {"detail": "This persona is still assigned to a challenge. Pick another coach there first."}
            ) from None

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        """Hand this custom coach to a teammate (they become the owner)."""
        persona = self.get_object()
        if persona.is_builtin:
            raise ValidationError({"detail": "Built-in coaches cannot be transferred."})
        if not self._may_write(persona):
            raise PermissionDenied("You can only transfer a roaster you created.")
        try:
            target_id = int(request.data.get("user") or 0)
        except (TypeError, ValueError):
            target_id = 0
        if not target_id or target_id == request.user.id:
            raise ValidationError({"user": "Pick a teammate to hand this coach to."})
        from custom_user.models import CustomUser
        from .serializers import _users_share_a_challenge
        target = get_object_or_404(CustomUser, pk=target_id)
        if not _users_share_a_challenge(request.user, target.id):
            raise ValidationError({"user": "You can only hand a coach to someone you share a challenge with."})
        persona.created_by = target
        persona.save(update_fields=["created_by", "updated_at"])
        return Response(
            DrillInstructorPersonaSerializer(persona, context={"request": request}).data
        )

    @action(detail=True, methods=["get"], renderer_classes=[ProtectedMediaRenderer])
    def picture(self, request, pk=None):
        """Serve the persona's custom profile picture - authenticated only.

        Uploaded artwork must not be publicly reachable (copyright): it is
        never served from the public /media/ path. Django checks the JWT
        here and, in production, hands the actual file delivery to nginx
        via X-Accel-Redirect (an internal, non-public location). In bare
        Django dev (DEBUG) the file is streamed directly.
        """
        try:
            persona = self.get_object()
        except Http404:
            return empty_picture_response()
        size = request.query_params.get("size")
        return serve_picture(persona.profile_picture, request=request, size=size)

    @action(detail=True, methods=["get"], url_path="body/(?P<slot>[123])", renderer_classes=[ProtectedMediaRenderer])
    def body_picture(self, request, pk=None, slot=None):
        """Serve a full-body reference photo - authenticated only.

        Same privacy model as the persona profile picture (the member-
        scoped queryset 404s outsiders); never on public /media/.
        """
        try:
            persona = self.get_object()
        except Http404:
            return empty_picture_response()
        field = getattr(persona, f"body_picture_{slot}", None)
        size = request.query_params.get("size")
        return serve_picture(field, request=request, size=size)


class DrillInstructorConfigViewSet(viewsets.ModelViewSet):
    """Per-competition Drill Instructor configuration.

    Reads: anyone who is owner of or participant in the competition.
    Writes: only the competition owner (same rule as ``IsOwnerOrReadOnly``
    for the parent competition).
    """

    serializer_class = DrillInstructorConfigSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return DrillInstructorConfig.objects.none()
        today = timezone.localdate()
        from .models import DailyOrder
        return (
            DrillInstructorConfig.objects
            .filter(Q(competition__owner=user) | Q(competition__user=user))
            .distinct()
            .select_related("competition", "persona", "previous_persona", "dunce")
            .prefetch_related(Prefetch(
                "daily_orders",
                queryset=DailyOrder.objects.filter(date=today).prefetch_related("completed_by"),
                to_attr="todays_orders",
            ))
            .order_by("competition__name")
        )

    def _ensure_owner(self, competition):
        if competition.owner_id != self.request.user.id and not self.request.user.is_staff:
            raise PermissionDenied("Only the competition owner can configure the Drill Instructor.")

    def perform_create(self, serializer):
        competition = serializer.validated_data.get("competition")
        self._ensure_owner(competition)
        if hasattr(competition, "drill_instructor"):
            raise PermissionDenied("Drill Instructor is already configured for this competition. Edit it instead.")
        serializer.save()

    def perform_update(self, serializer):
        self._ensure_owner(serializer.instance.competition)
        # Defence in depth: the serializer drops ``competition`` on
        # update, but a caller must not even be able to *name* a
        # challenge they don't own.
        self._ensure_owner(serializer.validated_data.get("competition", serializer.instance.competition))
        serializer.save()

    def perform_destroy(self, instance):
        self._ensure_owner(instance.competition)
        instance.delete()

    @action(detail=True, methods=["get"])
    def ballot(self, request, pk=None):
        """Candidates, tallies, the caller's vote, and the handover countdown."""
        from .ballot import ballot_payload_for_request
        return Response(ballot_payload_for_request(self.get_object(), request))

    @action(detail=True, methods=["post"])
    def vote(self, request, pk=None):
        """Cast or change the caller's vote for next week's coach."""
        from .ballot import ballot_payload_for_request, eligible_personas

        config = self.get_object()
        if not config.enabled:
            raise ValidationError({"detail": "The coach is not on duty in this challenge yet."})
        today = timezone.localdate()
        if config.competition.end_date < today:
            raise ValidationError({"detail": "This challenge has finished."})
        try:
            persona_id = int(request.data.get("persona") or 0)
        except (TypeError, ValueError):
            persona_id = 0
        if not persona_id:
            raise ValidationError({"persona": "Pick a coach."})
        persona = get_object_or_404(DrillInstructorPersona, pk=persona_id)
        if not eligible_personas(config.competition, incumbent_id=config.persona_id).filter(pk=persona.pk).exists():
            raise ValidationError({"persona": "That coach is not on this challenge's ballot."})
        # Serialize against the weekly tally: apply_persona_votes locks the
        # config row while it reads and resets votes; take the same lock
        # here so a vote can never land between its tally and its delete.
        from django.db import transaction
        with transaction.atomic():
            type(config).objects.select_for_update().get(pk=config.pk)
            DrillInstructorPersonaVote.objects.update_or_create(
                config=config,
                user=request.user,
                defaults={"persona": persona},
            )
        return Response(ballot_payload_for_request(config, request))


class DrillInstructorMessageViewSet(viewsets.ReadOnlyModelViewSet):
    """History of Drill Instructor messages for the Coach UI.

    Only thread roots are listed; replies (participants' and the coach's
    reactions) come nested inside their root message. Posting a reply is
    the single write action - every other message is written by the
    instructor's own tasks.
    """

    serializer_class = DrillInstructorMessageSerializer
    permission_classes = [IsAuthenticated]

    # Anti-spam / LLM-cost cap: each reply queues one coach reaction.
    MAX_REPLIES_PER_HOUR = 10
    MAX_REPLY_LEN = 500
    # Photos: a tight per-user daily cap (env-configurable) - every post
    # queues an LLM reaction (and possibly an image-edit roast), both of
    # which cost money, and a photo spam feed stops being fun quickly.
    MAX_PHOTOS_PER_DAY = settings.DRILL_MAX_PHOTOS_PER_DAY
    PHOTO_WINDOW_DAYS = settings.DRILL_PHOTO_WINDOW_DAYS
    MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB
    MAX_PHOTO_CAPTION_LEN = 500

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return DrillInstructorMessage.objects.none()
        qs = (
            DrillInstructorMessage.objects
            .filter(_competition_member(user))
            .filter(parent__isnull=True)
            .exclude(kind__in=[
                DrillInstructorMessage.KIND_DUNCE,
                DrillInstructorMessage.KIND_SIGH,
                DrillInstructorMessage.KIND_ECHO,
                DrillInstructorMessage.KIND_CLAIM,
                DrillInstructorMessage.KIND_WAR,
            ])
            .select_related("config", "config__competition", "config__persona", "persona", "workout", "workout__user")
            # Ordered prefetch the serializer actually iterates - a plain
            # prefetch_related was defeated by get_replies' own order_by,
            # costing one extra query per thread root.
            .prefetch_related(
                Prefetch(
                    "replies",
                    queryset=DrillInstructorMessage.objects.select_related("user").order_by("posted_at"),
                ),
                Prefetch(
                    "activity_reacts",
                    queryset=DrillInstructorActivityReact.objects.select_related("user").order_by("created_at"),
                ),
                Prefetch(
                    "workout__points_set",
                    # Goal/award (and their competition) must be present
                    # so the serializer can drop other challenges' points
                    # without a query per row. Do not filter this prefetch
                    # by competition: two messages can share a workout
                    # across challenges, and Prefetch is keyed on Workout.
                    queryset=Points.objects.select_related("goal", "award"),
                ),
                "config__competition__activitygoal_set",
                "workout__echoes_originated",
                "workout__echoes_held",
            )
            .order_by("-posted_at", "-pk")
        )
        competition = self.request.query_params.get("competition")
        if competition and competition.isdigit():
            qs = qs.filter(config__competition_id=int(competition))
        workout = self.request.query_params.get("workout")
        if workout and str(workout).isdigit():
            qs = qs.filter(workout_id=int(workout))
        return qs

    LIST_CACHE_TTL = 20
    LIST_DEFAULT = 15
    LIST_MAX = 50

    def list(self, request, *args, **kwargs):
        """Paginated when ``limit`` is set: ``{count, offset, limit, results}``.

        Old clients that omit ``limit`` still get a bare array, capped
        at ``LIST_MAX`` newest roots - the history of a long-running
        challenge is unbounded and serializing all of it (threads,
        reacts, points) was an easy way to pin a worker. The new APK
        always passes limit=15.
        """
        queryset = self.filter_queryset(self.get_queryset())
        limit_raw = request.query_params.get("limit")
        if limit_raw is None:
            serializer = self.get_serializer(list(queryset[:self.LIST_MAX]), many=True)
            return Response(serializer.data)

        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            limit = self.LIST_DEFAULT
        limit = max(1, min(limit, self.LIST_MAX))
        try:
            offset = int(request.query_params.get("offset") or 0)
        except (TypeError, ValueError):
            offset = 0
        offset = max(0, offset)

        competition = request.query_params.get("competition")
        workout = request.query_params.get("workout")
        cache_key = None
        # A workout lookup must not reuse the competition page cache.
        if competition and str(competition).isdigit() and not (workout and str(workout).isdigit()):
            generation = cache.get(f"feed-generation:{competition}", 0)
            cache_key = (
                f"drill-msg:{request.user.id}:{int(competition)}"
                f":g{generation}:o{offset}:l{limit}"
            )
            cached = cache.get(cache_key)
            if cached is not None:
                return Response(cached)

        total = queryset.count()
        page = list(queryset[offset:offset + limit])
        context = self.get_serializer_context()
        context["slim"] = True
        payload = {
            "count": total,
            "offset": offset,
            "limit": limit,
            "results": DrillInstructorMessageSerializer(page, many=True, context=context).data,
        }
        if cache_key:
            cache.set(cache_key, payload, self.LIST_CACHE_TTL)
        return Response(payload)

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        """Post a participant's reply under a coach message.

        The message must be visible to the user (owner or participant of
        the competition), a thread root, and the coach must be on duty.
        The coach's reaction is generated asynchronously by the
        ``post_reply_reaction`` task, so the response is the created
        reply itself - the reaction arrives with the next feed poll.
        """
        root = self.get_object()  # 404 unless owner/participant; roots only
        config = root.config

        if not config.enabled:
            return Response({"body": "The coach is benched for this competition - it can't react right now."},
                            status=status.HTTP_400_BAD_REQUEST)

        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"body": "Reply text is required."}, status=status.HTTP_400_BAD_REQUEST)
        if len(body) > self.MAX_REPLY_LEN:
            return Response({"body": f"Reply too long (max {self.MAX_REPLY_LEN} characters)."},
                            status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Every reply costs an LLM call. Take the user's row lock
            # before counting, exactly like ``photo`` does: a burst of
            # concurrent replies would otherwise all pass the count and
            # overshoot the hourly cap.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            hour_ago = timezone.now() - datetime.timedelta(hours=1)
            recent = DrillInstructorMessage.objects.filter(
                kind=DrillInstructorMessage.KIND_REPLY, user=request.user, posted_at__gte=hour_ago,
            ).count()
            if recent >= self.MAX_REPLIES_PER_HOUR:
                return Response(
                    {"body": f"Easy there - max {self.MAX_REPLIES_PER_HOUR} replies per hour. Give the coach a breather."},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            reply = DrillInstructorMessage.objects.create(
                config=config,
                kind=DrillInstructorMessage.KIND_REPLY,
                parent=root,
                user=request.user,
                body=body,
            )

        from .tasks import post_reply_reaction
        post_reply_reaction.delay(reply.id)
        _notify_reply_audience(reply)

        return Response(
            DrillInstructorReplySerializer(reply, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def react(self, request, pk=None):
        """Toggle an emoji stamp on an activity card.

        One stamp per person: the same emoji again removes it; a
        different emoji replaces the previous one. Only activity roots.
        """
        root = self.get_object()
        if root.kind != DrillInstructorMessage.KIND_ACTIVITY:
            return Response(
                {"emoji": "Reactions are only for workout activities."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        raw = request.data.get("emoji") or ""
        emoji = raw.strip() if isinstance(raw, str) else ""
        if emoji not in ACTIVITY_REACT_EMOJIS:
            return Response({"emoji": "Unknown reaction."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            existing = (
                DrillInstructorActivityReact.objects
                .select_for_update()
                .filter(message=root, user=request.user)
                .first()
            )
            if existing is None:
                DrillInstructorActivityReact.objects.create(
                    message=root, user=request.user, emoji=emoji,
                )
                on = True
            elif existing.emoji == emoji:
                existing.delete()
                on = False
            else:
                existing.emoji = emoji
                existing.save(update_fields=["emoji"])
                on = True

        # Re-read with user so the payload matches the feed serializer.
        root = (
            DrillInstructorMessage.objects
            .prefetch_related(Prefetch(
                "activity_reacts",
                queryset=DrillInstructorActivityReact.objects.select_related("user").order_by("created_at"),
            ))
            .get(pk=root.pk)
        )
        cid = getattr(getattr(root, "config", None), "competition_id", None)
        if cid:
            from custom_user.point_recalc import bump_feed_generation
            bump_feed_generation([cid])
        return Response(
            {"id": root.id, "on": on, "emoji": emoji, "reacts": activity_reacts_payload(root, request)},
            status=status.HTTP_200_OK,
        )

    def _visible_thread_roots(self, user):
        return (
            DrillInstructorMessage.objects
            .filter(_competition_member(user))
            .filter(parent__isnull=True)
            .select_related("config", "config__competition", "workout")
        )

    def _last_own_activity(self, user, competition_id):
        """The caller's most recent workout-comment thread in this challenge."""
        return (
            self._visible_thread_roots(user)
            .filter(
                config__competition_id=competition_id,
                kind=DrillInstructorMessage.KIND_ACTIVITY,
                workout__user=user,
            )
            .order_by("-posted_at")
            .first()
        )

    @action(detail=False, methods=["post"])
    def photo(self, request):
        """Attach a photo to one of the caller's own workout threads.

        The camera is available on every thread (including posts that
        @-mention the caller). When ``parent`` points at the caller's own
        activity comment the picture hangs right there; on any other
        thread (someone else's workout, a push, a nudge) it falls back to
        their most recent own activity comment in that challenge — never
        on someone else's workout and never as a standalone feed post.
        Either way the activity must be no older than
        ``DRILL_PHOTO_WINDOW_DAYS`` (default 5). ``competition`` instead
        of ``parent`` picks the challenge; the actual parent is resolved
        server-side.
        """
        no_workout = {
            "parent": "Photos hang under your latest workout. Log one and wait for the coach to comment first.",
        }
        user = request.user
        roots = self._visible_thread_roots(user)

        parent_id = request.data.get("parent")
        competition_id = request.data.get("competition")
        parent = None
        if parent_id not in (None, ""):
            try:
                parent_id = int(parent_id)
            except (TypeError, ValueError):
                return Response(no_workout, status=status.HTTP_400_BAD_REQUEST)
            hint = get_object_or_404(roots, pk=parent_id)
            competition_id = hint.config.competition_id
            if (
                hint.kind == DrillInstructorMessage.KIND_ACTIVITY
                and hint.workout_id
                and hint.workout.user_id == user.id
            ):
                parent = hint
        elif competition_id not in (None, ""):
            try:
                competition_id = int(competition_id)
            except (TypeError, ValueError):
                return Response(no_workout, status=status.HTTP_400_BAD_REQUEST)
            get_object_or_404(
                DrillInstructorConfig.objects.filter(
                    Q(competition__owner=user) | Q(competition__user=user),
                    competition_id=competition_id,
                ).distinct()
            )
        else:
            return Response(no_workout, status=status.HTTP_400_BAD_REQUEST)

        if parent is None:
            parent = self._last_own_activity(user, competition_id)
            if parent is None:
                return Response(no_workout, status=status.HTTP_400_BAD_REQUEST)

        window = datetime.timedelta(days=self.PHOTO_WINDOW_DAYS)
        if timezone.now() - parent.posted_at > window:
            return Response(
                {"image": f"Photos can be added within {self.PHOTO_WINDOW_DAYS} days of the workout."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if parent.replies.filter(kind=DrillInstructorMessage.KIND_PHOTO).exists():
            return Response(
                {"image": "This workout already has a photo."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        config = parent.config
        if not config.enabled:
            return Response({"competition": "The coach is benched for this competition - photo posts are paused."},
                            status=status.HTTP_400_BAD_REQUEST)

        # Cheap quota gate before the upload is even looked at: the
        # Pillow re-encode below is the expensive part of this endpoint
        # and a capped user must not be able to burn CPU on it. The
        # authoritative re-check runs under the row lock further down.
        day_ago = timezone.now() - datetime.timedelta(hours=24)
        if self._recent_photo_count(request.user, day_ago) >= self.MAX_PHOTOS_PER_DAY:
            return self._photo_quota_response()

        # Photo posts only make sense when the coach can actually see
        # them: the feature is hidden in the UI and refused here when the
        # configured LLM rejects image input. Cache-only read - the
        # probe is a real (up to 10s) network call and must not run
        # inside a request; queue it and ask the client to retry.
        vision, _edit = read_cached_capabilities()
        if vision is None:
            if cache.add("drill-caps-probe-queued", 1, 120):
                from .tasks import probe_llm_capabilities
                probe_llm_capabilities.delay()
            return Response(
                {"image": "Checking whether the AI model can see pictures - please try again shortly."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not vision:
            return Response(
                {"image": "The configured AI model can't see pictures - photo posts are unavailable on this server."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        image = request.FILES.get("image")
        if image is None:
            return Response({"image": "A picture file is required."}, status=status.HTTP_400_BAD_REQUEST)
        from rest_framework.exceptions import ValidationError as DrfValidationError
        from workout_challenge.images import validate_and_reencode_image
        try:
            image = validate_and_reencode_image(image, max_bytes=self.MAX_PHOTO_BYTES, max_side=1600)
        except DrfValidationError as exc:
            detail = exc.detail
            message = detail[0] if isinstance(detail, list) else detail
            return Response({"image": str(message)}, status=status.HTTP_400_BAD_REQUEST)

        caption = (request.data.get("caption") or "").strip()
        if len(caption) > self.MAX_PHOTO_CAPTION_LEN:
            return Response({"caption": f"Caption too long (max {self.MAX_PHOTO_CAPTION_LEN} characters)."},
                            status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Serialize per-user photo posts across different activity threads.
            # Counting before acquiring this row lock lets concurrent requests
            # both pass the quota check and overshoot the limit.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            day_ago = timezone.now() - datetime.timedelta(hours=24)
            if self._recent_photo_count(request.user, day_ago) >= self.MAX_PHOTOS_PER_DAY:
                return self._photo_quota_response()

            parent = DrillInstructorMessage.objects.select_for_update().get(pk=parent.pk)
            if parent.replies.filter(kind=DrillInstructorMessage.KIND_PHOTO).exists():
                return Response(
                    {"image": "This workout already has a photo."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            message = DrillInstructorMessage.objects.create(
                config=config,
                kind=DrillInstructorMessage.KIND_PHOTO,
                parent=parent,
                user=request.user,
                body=caption,
                image=image,
            )
            try:
                from competition.scorer import grant_photo_bonus
                grant_photo_bonus(parent.workout, config.competition)
            except Exception:
                # The photo post itself is saved; a failed bonus must not
                # 500 it - but it must be visible in the logs.
                logger.warning("Photo bonus grant failed for message %s", message.pk, exc_info=True)
            try:
                from .echoes import attach_echo_image
                if parent.workout_id:
                    attach_echo_image(parent.workout, config, message.image)
            except Exception:
                logger.warning("Echo image attach failed for message %s", message.pk, exc_info=True)

        try:
            _notify_reply_audience(message)
        except Exception:
            logger.warning("Reply-audience notify failed for message %s", message.pk, exc_info=True)

        try:
            from .game import evaluate_photo_game
            evaluate_photo_game(message)
        except Exception:
            logger.warning("Photo game eval failed for message %s", message.pk, exc_info=True)

        from .tasks import post_reply_reaction
        post_reply_reaction.delay(message.id)

        return Response(
            DrillInstructorMessageSerializer(message, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @staticmethod
    def _recent_photo_count(user, since):
        return DrillInstructorMessage.objects.filter(
            kind=DrillInstructorMessage.KIND_PHOTO,
            user_id=user.pk,
            posted_at__gte=since,
        ).count()

    def _photo_quota_response(self):
        return Response(
            {"image": f"That's enough pictures for today - max {self.MAX_PHOTOS_PER_DAY} per day."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    @action(detail=True, methods=["get"], renderer_classes=[ProtectedMediaRenderer])
    def picture(self, request, pk=None):
        """Serve a photo post's image - owner/participants only.

        Same privacy model as profile pictures: never on public /media/,
        Django checks membership (the member-scoped queryset 404s
        outsiders), production file delivery goes to nginx via
        X-Accel-Redirect; bare Django dev (DEBUG) streams the file.

        NOT the viewset's roots-only queryset: the coach's roast remix
        hangs on a child (reaction) message, so any message of a
        competition the user belongs to must resolve here.
        """
        message = DrillInstructorMessage.objects.filter(
            _competition_member(request.user)
        ).filter(pk=pk).first()
        if message is None:
            return empty_picture_response()
        size = request.query_params.get("size")
        return serve_picture(message.image, request=request, size=size)

    # The swipe box shows the newest roasts across the user's
    # competitions; older cards fall off the edge (they stay in the
    # competition threads anyway).
    ROAST_BOX_LIMIT = 50

    @action(detail=False, methods=["get"])
    def roasts(self, request):
        """Roast cards for the Coach page's hot-or-not swipe box.

        Every coach reaction that carries an image (the remixed posters),
        newest first, scoped to the caller's competitions. Cards the
        caller has already rated are omitted - one vote per picture.
        """
        already_voted = DrillInstructorPhotoVote.objects.filter(
            user=request.user,
        ).values("message_id")
        qs = (
            DrillInstructorMessage.objects
            .filter(_competition_member(request.user))
            .filter(kind=DrillInstructorMessage.KIND_REACTION, user__isnull=True)
            .exclude(image="")
            .exclude(image__isnull=True)
            .exclude(pk__in=already_voted)
            .select_related("config", "config__competition", "config__persona", "persona", "parent", "parent__user")
            .prefetch_related(
                Prefetch(
                    "photo_votes",
                    queryset=DrillInstructorPhotoVote.objects.filter(user=request.user),
                    to_attr="my_votes",
                ),
                Prefetch(
                    "parent__replies",
                    queryset=DrillInstructorMessage.objects.filter(
                        kind=DrillInstructorMessage.KIND_PHOTO,
                    ).select_related("user"),
                ),
            )
            .annotate(
                hot_votes=Count("photo_votes", filter=Q(photo_votes__hot=True), distinct=True),
                not_votes=Count("photo_votes", filter=Q(photo_votes__hot=False), distinct=True),
                last_hot_at=Max("photo_votes__created_at", filter=Q(photo_votes__hot=True)),
                react_count=_roast_react_count(),
            )
            .distinct()
            .order_by("-posted_at")[: self.ROAST_BOX_LIMIT]
        )
        return Response(RoastCardSerializer(qs, many=True, context={"request": request}).data)

    HALL_SIZE = 50

    @action(detail=False, methods=["get"])
    def hall(self, request):
        """Newest roasted photos the caller can see (Hall of Roasts).

        Optional ``competition`` limits the list to one challenge; omit it
        for every challenge the caller owns or is in (Coach page).
        """
        try:
            competition_id = int(request.query_params.get("competition") or 0)
        except (TypeError, ValueError):
            competition_id = 0
        qs = (
            DrillInstructorMessage.objects
            .filter(_competition_member(request.user))
            .filter(kind=DrillInstructorMessage.KIND_REACTION, user__isnull=True)
            .exclude(image="")
            .exclude(image__isnull=True)
        )
        if competition_id:
            qs = qs.filter(config__competition_id=competition_id)
        qs = (
            qs.select_related("config", "config__competition", "config__persona", "persona", "parent", "parent__user")
            .prefetch_related(
                Prefetch(
                    "photo_votes",
                    queryset=DrillInstructorPhotoVote.objects.filter(user=request.user),
                    to_attr="my_votes",
                ),
                Prefetch(
                    "parent__replies",
                    queryset=DrillInstructorMessage.objects.filter(
                        kind=DrillInstructorMessage.KIND_PHOTO,
                    ).select_related("user"),
                ),
            )
            .annotate(
                hot_votes=Count("photo_votes", filter=Q(photo_votes__hot=True), distinct=True),
                not_votes=Count("photo_votes", filter=Q(photo_votes__hot=False), distinct=True),
                last_hot_at=Max("photo_votes__created_at", filter=Q(photo_votes__hot=True)),
                react_count=_roast_react_count(),
            )
            .distinct()
            .order_by("-posted_at")[: self.HALL_SIZE]
        )
        cards = list(qs)
        # Stamps live on the activity thread ROOT (parent, or grandparent
        # for roasts of photo replies). Bulk-attach it so the serializer
        # can expose thread_id/thread_reacts without N+1 queries - the
        # fullscreen hall viewer stamps directly from the card.
        root_ids = {(c.parent.parent_id or c.parent_id) for c in cards if c.parent_id}
        roots = {
            r.pk: r
            for r in DrillInstructorMessage.objects
            .filter(pk__in=root_ids)
            .prefetch_related("activity_reacts__user")
        }
        for c in cards:
            c.thread_root = roots.get(c.parent.parent_id or c.parent_id) if c.parent_id else None
        return Response(RoastCardSerializer(cards, many=True, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def vote(self, request, pk=None):
        """Cast the caller's one hot-or-not vote on a roast card.

        A second vote on the same picture is refused (409) - the unique
        constraint is the source of truth; this is the API face of it.
        """
        # NOT the roots-only queryset: roasts are child messages - scope
        # by competition membership directly (same pattern as picture()).
        message = get_object_or_404(
            DrillInstructorMessage.objects.filter(_competition_member(request.user)),
            pk=pk,
        )
        if not message.image or message.user_id is not None or message.kind != DrillInstructorMessage.KIND_REACTION:
            return Response({"message": "Only the coach's roasted photos can be voted on."},
                            status=status.HTTP_400_BAD_REQUEST)

        hot = request.data.get("hot")
        if not isinstance(hot, bool):
            return Response({"hot": "true or false required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                vote = DrillInstructorPhotoVote.objects.create(
                    message=message, user=request.user, hot=hot,
                )
        except IntegrityError:
            return Response(
                {"detail": "You already rated this picture."},
                status=status.HTTP_409_CONFLICT,
            )
        tally = message.photo_votes.aggregate(
            hot_votes=Count("id", filter=Q(hot=True)),
            not_votes=Count("id", filter=Q(hot=False)),
        )
        return Response({"id": message.id, "my_vote": vote.hot, **tally}, status=status.HTTP_200_OK)


class DrillInstructorTestMessageView(APIView):
    """POST a one-off test message - runs the same Celery task the
    settings UI uses so the result shows up in the audit log.
    """

    MAX_BODY_LEN = 1000

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            config = DrillInstructorConfig.objects.select_related("competition").get(pk=pk)
        except DrillInstructorConfig.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        if config.competition.owner_id != request.user.id and not request.user.is_staff:
            return Response({"detail": "Only the competition owner can send a test message."},
                            status=status.HTTP_403_FORBIDDEN)

        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"body": "Message body is required."}, status=status.HTTP_400_BAD_REQUEST)
        if len(body) > self.MAX_BODY_LEN:
            return Response(
                {"body": f"Message body too long (max {self.MAX_BODY_LEN} characters)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from .tasks import post_test_message
        post_test_message.delay(config.id, body)
        return Response({"status": "queued"}, status=status.HTTP_202_ACCEPTED)


class LegendEchoViewSet(viewsets.ReadOnlyModelViewSet):
    """Living trophies on the feed. DELETE is owner-only.

    Members can list and (holders) upload art. Succession is automatic:
    a harder session in the same sport takes the relic.
    """

    serializer_class = LegendEchoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # No writes on a read endpoint: season-end immortalization runs
        # from the beat sweep (drill_instructor.tasks.immortalize_finished_echoes).
        from .echoes import pictured_first, visible_echoes
        user = self.request.user
        qs = (
            visible_echoes(LegendEcho.objects.filter(_competition_member(user)))
            .select_related(
                "origin_user", "holder", "config", "config__competition", "config__persona",
            )
            .distinct()
        )
        try:
            competition_id = int(self.request.query_params.get("competition") or 0)
        except (TypeError, ValueError):
            competition_id = 0
        if competition_id:
            qs = qs.filter(config__competition_id=competition_id)
        return pictured_first(qs)

    def destroy(self, request, *args, **kwargs):
        echo = self.get_object()
        competition = echo.config.competition
        if competition.owner_id != request.user.id and not request.user.is_staff:
            raise PermissionDenied("Only the challenge owner can delete an Echo.")
        from .echoes import delete_echo
        delete_echo(echo)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], renderer_classes=[ProtectedMediaRenderer])
    def picture(self, request, pk=None):
        try:
            echo = self.get_object()
        except Http404:
            return empty_picture_response()
        size = request.query_params.get("size")
        return serve_picture(echo.image, request=request, size=size)

