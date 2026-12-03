import logging
import re
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers

from competition.scorer import ORDER_AWARD_NAME, PHOTO_AWARD_NAME, sport_factor
from custom_user.serializers import user_picture_url

from .formatters import format_workout_summary

logger = logging.getLogger(__name__)


def _users_share_a_challenge(user, other_id):
    """True when ``user`` and ``other_id`` are both in at least one competition."""
    if not user or not other_id or user.pk == other_id:
        return False
    from competition.models import Competition
    mine = Competition.objects.filter(Q(owner=user) | Q(user=user))
    return mine.filter(Q(owner_id=other_id) | Q(user__id=other_id)).exists()


def _is_staff_or_owner(request, competition):
    """May the requester see operator-only fields (``last_error`` etc.)?

    Anonymous users have ``pk is None``; a plain ``user.pk == owner_id``
    comparison would match a config whose competition could not be
    resolved (owner_id None), so authentication is checked explicitly.
    """
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_staff", False):
        return True
    owner_id = getattr(competition, "owner_id", None)
    return owner_id is not None and user.pk == owner_id
from .models import (
    DrillInstructorConfig,
    DrillInstructorMessage,
    DrillInstructorPersona,
    LegendEcho,
)
from .languages import COACH_LANGUAGES


def _persona_picture_url(persona):
    """URL of the persona's custom profile picture - always the
    authenticated endpoint, never the raw /media/ path (uploaded artwork
    must not be publicly reachable).

    Deliberately a RELATIVE path (no scheme/host): the app can sit
    behind a reverse proxy that rewrites the Host header, so an
    absolute URL built from the request would point at the internal
    host (e.g. ``http://localhost/...``) - unreachable for the browser
    and blocked by CSP ``connect-src 'self'`` anyway. A relative path
    resolves against the page origin, which is always correct.
    """
    if not persona.profile_picture:
        return None
    return reverse("drill-persona-picture", kwargs={"pk": persona.pk})


def _persona_body_picture_url(persona, slot):
    """Same privacy model as the profile picture (authenticated only)."""
    if not getattr(persona, f"body_picture_{slot}", None):
        return None
    return reverse("drill-persona-body-picture", kwargs={"pk": persona.pk, "slot": slot})


class DrillInstructorPersonaSerializer(serializers.ModelSerializer):
    """Persona serializer.

    Read: built-ins plus the caller's own custom roasters (staff sees
    every custom too). ``system_prompt`` is returned only to staff and
    to the persona's creator - other users never see the briefing
    (prompt-injection surface). ``mine`` is true when the caller created
    this persona.
    """

    MAX_PROFILE_PICTURE_BYTES = 5 * 1024 * 1024  # 5 MB

    theme_color = serializers.RegexField(
        regex=r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$",
        required=False,
        allow_blank=True,
        error_messages={"invalid": "Use a hex colour like #d7ff3e."},
    )
    language = serializers.ChoiceField(choices=COACH_LANGUAGES, default="en")

    # Read path: the authenticated endpoint URL (see _persona_picture_url).
    # Write path: uploads arrive as ``profile_picture_upload`` (multipart)
    # and map onto the model's profile_picture field.
    profile_picture = serializers.SerializerMethodField()
    # FileField not ImageField: Django's ImageField rejects HEIC before
    # we can re-encode iPhone/Galaxy photos.
    profile_picture_upload = serializers.FileField(
        write_only=True, required=False, allow_null=True, source="profile_picture"
    )
    # Full-body reference photos (self-created coaches): the image edits
    # lock the coach's build/outfit to these instead of inventing a body.
    body_picture_1 = serializers.SerializerMethodField()
    body_picture_2 = serializers.SerializerMethodField()
    body_picture_3 = serializers.SerializerMethodField()
    body_picture_1_upload = serializers.FileField(
        write_only=True, required=False, allow_null=True, source="body_picture_1"
    )
    body_picture_2_upload = serializers.FileField(
        write_only=True, required=False, allow_null=True, source="body_picture_2"
    )
    body_picture_3_upload = serializers.FileField(
        write_only=True, required=False, allow_null=True, source="body_picture_3"
    )
    clear_body_picture_1 = serializers.BooleanField(write_only=True, required=False, default=False)
    clear_body_picture_2 = serializers.BooleanField(write_only=True, required=False, default=False)
    clear_body_picture_3 = serializers.BooleanField(write_only=True, required=False, default=False)
    mine = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = DrillInstructorPersona
        fields = [
            "id",
            "name",
            "description",
            "tagline",
            "avatar",
            "profile_picture",
            "profile_picture_upload",
            "body_picture_1",
            "body_picture_2",
            "body_picture_3",
            "body_picture_1_upload",
            "body_picture_2_upload",
            "body_picture_3_upload",
            "clear_body_picture_1",
            "clear_body_picture_2",
            "clear_body_picture_3",
            "theme_color",
            "language",
            "system_prompt",
            "is_builtin",
            "is_shared",
            "mine",
            "created_by",
            "created_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["is_builtin", "mine", "created_by", "created_by_name", "created_at", "updated_at"]

    def get_mine(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and obj.created_by_id == user.id)

    def get_created_by_name(self, obj):
        if obj.created_by_id is None:
            return None
        return obj.created_by.first_name or obj.created_by.username or None

    def validate_language(self, value):
        code = (value or "").strip().lower()
        allowed = {choice for choice, _name in COACH_LANGUAGES}
        if code not in allowed:
            raise serializers.ValidationError("Choose a supported coach language.")
        return code

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        # Voice briefing: staff see every prompt; a creator sees their own.
        owns = bool(user and user.is_authenticated and instance.created_by_id == user.id)
        staff = bool(user and (user.is_staff or user.is_superuser))
        if not (staff or owns):
            rep.pop("system_prompt", None)
        return rep

    def get_body_picture_1(self, obj):
        return _persona_body_picture_url(obj, 1)

    def get_body_picture_2(self, obj):
        return _persona_body_picture_url(obj, 2)

    def get_body_picture_3(self, obj):
        return _persona_body_picture_url(obj, 3)

    def _validate_body_upload(self, value):
        if value is None:
            return value
        from workout_challenge.images import validate_and_reencode_image
        # Full-body shots keep more detail than the 512px headshot.
        return validate_and_reencode_image(value, max_bytes=self.MAX_PROFILE_PICTURE_BYTES, max_side=1024)

    def validate_body_picture_1_upload(self, value):
        return self._validate_body_upload(value)

    def validate_body_picture_2_upload(self, value):
        return self._validate_body_upload(value)

    def validate_body_picture_3_upload(self, value):
        return self._validate_body_upload(value)

    def create(self, validated_data):
        for slot in (1, 2, 3):
            validated_data.pop(f"clear_body_picture_{slot}", False)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        clear_body = {slot: validated_data.pop(f"clear_body_picture_{slot}", False) for slot in (1, 2, 3)}
        instance = super().update(instance, validated_data)
        update_fields = []
        for slot, clear in clear_body.items():
            field = f"body_picture_{slot}"
            if clear and not validated_data.get(field):
                old = getattr(instance, field)
                if old:
                    old.delete(save=False)
                setattr(instance, field, None)
                update_fields.append(field)
        if update_fields:
            update_fields.append("updated_at")
            instance.save(update_fields=update_fields)
        return instance

    def get_profile_picture(self, obj):
        return _persona_picture_url(obj)

    def validate_profile_picture_upload(self, value):
        if value is None:
            return value
        from workout_challenge.images import validate_and_reencode_image
        return validate_and_reencode_image(value, max_bytes=self.MAX_PROFILE_PICTURE_BYTES, max_side=512)

    def validate_avatar(self, value):
        # Either a built-in artwork key (letters/digits/dash/underscore -
        # rendered as /personas/<key>.svg) or a single emoji character.
        value = (value or "").strip()
        if not value:
            return value
        if len(value) <= 40 and re.fullmatch(r"[a-z0-9_-]+", value):
            return value
        if len(value) <= 8:  # emoji (may be a surrogate pair / zwj sequence)
            return value
        raise serializers.ValidationError(
            "Avatar must be an artwork key (a-z, 0-9, -, _) or a single emoji."
        )


class DrillInstructorConfigSerializer(serializers.ModelSerializer):
    """Per-competition Drill Instructor configuration.

    Persona + toggles. ``last_posted_at``, ``messages_posted`` and
    ``last_error`` are read-only bookkeeping for the audit log.
    """

    last_posted_at = serializers.DateTimeField(read_only=True)
    messages_posted = serializers.IntegerField(read_only=True)
    last_error = serializers.CharField(read_only=True)
    competition_name = serializers.CharField(source="competition.name", read_only=True)
    # Whether the configured LLM accepts image input (probed + cached in
    # llm_client.check_vision_capability). The photo-post button and the
    # photo endpoint both gate on this - a text-only model means no
    # photo feature at all.
    vision_capable = serializers.SerializerMethodField()
    # Whether an image-EDIT model is reachable (LLM_IMAGE_* or the chat
    # endpoint's image models). Gates the hot-or-not roast box on the
    # Coach page.
    image_edit_capable = serializers.SerializerMethodField()
    mood = serializers.SerializerMethodField()
    dunce = serializers.SerializerMethodField()
    my_tags = serializers.SerializerMethodField()

    class Meta:
        model = DrillInstructorConfig
        fields = [
            "id",
            "competition",
            "competition_name",
            "enabled",
            "persona",
            "persona_detail",
            "comment_on_activity",
            "nudge_on_inactivity",
            "random_push",
            "send_push_on_activity",
            "daily_prompt",
            "last_posted_at",
            "messages_posted",
            "last_error",
            "vision_capable",
            "image_edit_capable",
            "mood",
            "dunce",
            "my_tags",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not _is_staff_or_owner(self.context.get("request"), getattr(instance, "competition", None)):
            data.pop("last_error", None)
        return data

    def validate_persona(self, persona):
        # Only a built-in or one you created - assigning someone else's
        # custom prompt to a challenge you own would let them write the
        # coach for your group.
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            raise serializers.ValidationError("Authentication required.")
        if user.is_staff or user.is_superuser:
            return persona
        if persona.is_builtin or persona.created_by_id == user.id:
            return persona
        # Weekly vote may have seated someone else's custom roaster;
        # the owner can keep that incumbent without being blocked.
        if self.instance and self.instance.persona_id == persona.id:
            return persona
        if persona.is_shared and _users_share_a_challenge(user, persona.created_by_id):
            return persona
        raise serializers.ValidationError(
            "You can only pick a built-in persona, one you created, or one a teammate released."
        )

    def update(self, instance, validated_data):
        # The competition is fixed at create time (same rule as
        # TeamSerializer / ActivityGoalSerializer): the owner check in
        # the view runs against the current competition, so letting a
        # PATCH re-bind the config would move this persona/prompt and
        # its pushes onto someone else's challenge.
        validated_data.pop("competition", None)
        # Manual coach pick must stamp handover the same way the weekly
        # vote does, so the New-coach box appears for ≤24 hours (#32).
        new_persona = validated_data.get("persona")
        old_persona = instance.persona
        switched = (
            new_persona is not None
            and old_persona is not None
            and old_persona.pk != new_persona.pk
        )
        instance = super().update(instance, validated_data)
        if switched:
            instance.previous_persona = old_persona
            instance.persona_changed_at = timezone.now()
            instance.save(update_fields=["previous_persona", "persona_changed_at", "updated_at"])
        return instance

    def _capability_flags(self):
        """(vision, image_edit) for the photo/roast features.

        Cache-only read: the actual probes make real HTTP calls and would
        stall this hot serializer past the client's fetch timeout on a
        cold cache. A miss queues a background probe (throttled); the
        next config refetch (mount or 60s poll) picks up the result.
        """
        cached = getattr(self, "_caps", None)
        if cached is not None:
            return cached
        from django.core.cache import cache

        from .llm_client import read_cached_capabilities

        vision, edit = read_cached_capabilities()
        if vision is None or edit is None:
            if cache.add("drill-caps-probe-queued", 1, 120):
                from .tasks import probe_llm_capabilities
                probe_llm_capabilities.delay()
        self._caps = (bool(vision), bool(edit))
        return self._caps

    def get_vision_capable(self, obj):
        return self._capability_flags()[0]

    def get_image_edit_capable(self, obj):
        return self._capability_flags()[1]

    def get_mood(self, obj):
        if not obj.pk:
            return None
        from .game import coach_mood
        try:
            return coach_mood(obj)
        except Exception:
            logger.warning("Coach mood failed for config %s", obj.pk, exc_info=True)
            return None

    def get_daily_order(self, obj):
        if not obj.pk:
            return None
        from .game import order_payload
        orders = getattr(obj, "todays_orders", None)
        if orders is None:
            from django.utils import timezone
            orders = list(obj.daily_orders.filter(date=timezone.localdate()).prefetch_related("completed_by"))
        if not orders:
            return None
        request = self.context.get("request")
        return order_payload(orders[0], getattr(request, "user", None))

    def get_dunce(self, obj):
        # Compatibility field for older clients; never expose an individual's
        # activity/relative standing as a public label.
        return None

    def get_my_tags(self, obj):
        from .game import tag_payload
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return []
        try:
            return tag_payload(user)
        except Exception:
            logger.warning("Tag payload failed for user %s", user.pk, exc_info=True)
            return []

    persona_detail = DrillInstructorPersonaSerializer(source="persona", read_only=True)

    def validate(self, attrs):
        enabled = attrs.get("enabled", getattr(self.instance, "enabled", False))
        if not enabled:
            return attrs

        # A persona is the only thing required to enable the instructor.
        persona = attrs.get("persona", getattr(self.instance, "persona", None))
        if not persona:
            raise serializers.ValidationError(
                {"persona": "Required when the Drill Instructor is enabled."}
            )

        return attrs


def _persona_for_message(obj):
    """Persona that was on duty when this message was written.

    New rows snapshot ``persona`` at insert; older rows fall back to
    the config's current persona (the pre-snapshot behaviour).
    """
    if not hasattr(obj, "_persona_snap"):
        obj._persona_snap = obj.persona or getattr(obj.config, "persona", None)
    return obj._persona_snap


def _message_image_url(obj):
    if not obj.image:
        return None
    return reverse("drill-message-picture", kwargs={"pk": obj.pk})


def activity_reacts_payload(obj, request=None):
    """Group emoji stamps on an activity: count, whether the caller
    stamped it, and who (first names + picture URLs)."""
    if obj.kind != DrillInstructorMessage.KIND_ACTIVITY:
        return []
    rows = list(obj.activity_reacts.all())
    if not rows:
        return []
    caller_id = getattr(getattr(request, "user", None), "id", None)
    buckets = {}
    order = []
    for row in rows:
        if row.emoji not in buckets:
            buckets[row.emoji] = {
                "emoji": row.emoji,
                "count": 0,
                "me": False,
                "people": [],
            }
            order.append(row.emoji)
        bucket = buckets[row.emoji]
        bucket["count"] += 1
        if row.user_id == caller_id:
            bucket["me"] = True
        person = row.user
        bucket["people"].append({
            "id": person.id,
            "name": person.first_name or person.username or "Athlete",
            "picture": user_picture_url(person),
        })
    return [buckets[key] for key in order]


class DrillInstructorReplySerializer(serializers.ModelSerializer):
    """One entry inside a coach-message thread: a participant's reply
    (``is_coach=false``) or the coach's reaction to it (``is_coach=true``,
    rendered with the thread root's persona fields).
    """

    is_coach = serializers.SerializerMethodField()
    author_id = serializers.IntegerField(source="user_id", read_only=True)
    author_name = serializers.SerializerMethodField()
    author_profile_picture = serializers.SerializerMethodField()
    # The coach's roasted-photo remix hangs under the photo post as a
    # reaction - same authenticated endpoint as the root's image.
    image = serializers.SerializerMethodField()

    class Meta:
        model = DrillInstructorMessage
        fields = ["id", "kind", "body", "posted_at", "is_coach", "author_id", "author_name", "author_profile_picture", "image"]
        read_only_fields = fields

    def get_is_coach(self, obj):
        return obj.user_id is None

    def get_image(self, obj):
        return _message_image_url(obj)

    def get_author_name(self, obj):
        if obj.user_id is None:
            return None
        return obj.user.first_name or obj.user.username or None

    def get_author_profile_picture(self, obj):
        if obj.user_id is None:
            return None
        return user_picture_url(obj.user)


class DrillInstructorMessageSerializer(serializers.ModelSerializer):
    """Message plus the context the Coach UI needs to render a rich feed.

    Everything is denormalised into one payload so the mobile feed doesn't
    have to fan out into N extra queries per bubble. Thread replies are
    nested oldest-first so the conversation reads top to bottom.

    Photo posts (kind=photo) are participant-authored thread roots: they
    carry the image URL (authenticated endpoint, like profile pictures)
    plus the author's name/picture for the bubble header.
    """

    competition_id = serializers.IntegerField(source="config.competition_id", read_only=True)
    competition_name = serializers.CharField(source="config.competition.name", read_only=True)
    persona_name = serializers.SerializerMethodField()
    persona_tagline = serializers.SerializerMethodField()
    persona_avatar = serializers.SerializerMethodField()
    persona_profile_picture = serializers.SerializerMethodField()
    persona_theme_color = serializers.SerializerMethodField()
    athlete_name = serializers.SerializerMethodField()
    athlete_profile_picture = serializers.SerializerMethodField()
    workout_user_id = serializers.SerializerMethodField()
    workout_summary = serializers.SerializerMethodField()
    points_capped = serializers.SerializerMethodField()
    points_raw = serializers.SerializerMethodField()
    points_breakdown = serializers.SerializerMethodField()
    order_ribbon = serializers.SerializerMethodField()
    photo_action = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    author_id = serializers.IntegerField(source="user_id", read_only=True, allow_null=True)
    author_name = serializers.SerializerMethodField()
    author_profile_picture = serializers.SerializerMethodField()
    reacts = serializers.SerializerMethodField()
    echoes = serializers.SerializerMethodField()
    athlete_echoes_held = serializers.SerializerMethodField()

    class Meta:
        model = DrillInstructorMessage
        fields = [
            "id",
            "config",
            "kind",
            "workout",
            "body",
            "posted_at",
            "success",
            "error",
            "competition_id",
            "competition_name",
            "persona_name",
            "persona_tagline",
            "persona_avatar",
            "persona_profile_picture",
            "persona_theme_color",
            "athlete_name",
            "athlete_profile_picture",
            "workout_user_id",
            "workout_summary",
            "points_capped",
            "points_raw",
            "points_breakdown",
            "order_ribbon",
            "photo_action",
            "replies",
            "image",
            "author_id",
            "author_name",
            "author_profile_picture",
            "reacts",
            "echoes",
            "athlete_echoes_held",
        ]
        read_only_fields = fields

    def to_representation(self, instance):
        try:
            data = super().to_representation(instance)
        except Exception:
            # One corrupt row (a half-written ski photo, a missing file)
            # must not 500 the whole coach feed.
            logger.exception("Coach message %s could not be serialized", getattr(instance, "pk", None))
            return self._safe_stub(instance)
        competition = getattr(getattr(instance, "config", None), "competition", None)
        if not _is_staff_or_owner(self.context.get("request"), competition):
            data.pop("error", None)
        return data

    @staticmethod
    def _safe_stub(instance):
        posted = getattr(instance, "posted_at", None)
        posted_at = posted.isoformat() if hasattr(posted, "isoformat") else None
        competition_id = None
        try:
            competition_id = instance.config.competition_id
        except Exception:
            competition_id = None
        return {
            "id": getattr(instance, "pk", None),
            "config": getattr(instance, "config_id", None),
            "kind": getattr(instance, "kind", None) or "push",
            "workout": None,
            "body": "",
            "posted_at": posted_at,
            "success": False,
            "competition_id": competition_id,
            "competition_name": None,
            "persona_name": None,
            "persona_tagline": None,
            "persona_avatar": None,
            "persona_profile_picture": None,
            "persona_theme_color": None,
            "athlete_name": None,
            "athlete_profile_picture": None,
            "workout_user_id": None,
            "workout_summary": None,
            "points_capped": None,
            "points_raw": None,
            "points_breakdown": [],
            "order_ribbon": False,
            "photo_action": None,
            "replies": [],
            "image": None,
            "author_id": None,
            "author_name": None,
            "author_profile_picture": None,
            "reacts": [],
            "echoes": [],
            "athlete_echoes_held": 0,
        }

    def get_photo_action(self, obj):
        if obj.kind != DrillInstructorMessage.KIND_ACTIVITY or not obj.workout_id:
            return None
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return None
        workout = obj.workout
        if workout is None or workout.user_id != user.pk:
            return None
        photo_window = timedelta(days=getattr(settings, "DRILL_PHOTO_WINDOW_DAYS", 5))
        cutoff = timezone.now() - photo_window
        if obj.posted_at < cutoff or obj.replies.filter(kind=DrillInstructorMessage.KIND_PHOTO).exists():
            return None

        # One photo can serve both purposes. Prefer the Echo action so a
        # relic photo is never framed as a second, unrelated chore.
        unpictured_echo = LegendEcho.objects.filter(
            config_id=obj.config_id, holder_workout_id=workout.pk,
        ).filter(Q(image__isnull=True) | Q(image="")).exists()
        if unpictured_echo:
            return "echo"

        from .echoes import _beats, judge_echo, visible_echoes
        live_echoes = visible_echoes(LegendEcho.objects.filter(
            config_id=obj.config_id,
            status__in=(LegendEcho.STATUS_UNDEFEATED, LegendEcho.STATUS_CONTESTED),
        ))
        if any(_beats(workout, echo) for echo in live_echoes):
            return "echo"
        cache = self.context.setdefault("_photo_echo_judgments", {})
        judgment_key = (
            workout.pk, workout.duration, workout.distance,
            workout.sport_type, workout.start_datetime,
        )
        if judgment_key not in cache:
            cache[judgment_key] = bool(judge_echo(workout, obj.config))
        if cache[judgment_key]:
            return "echo"

        from .models import DailyOrder
        order = DailyOrder.objects.filter(
            config_id=obj.config_id, date=timezone.localdate(), kind=DailyOrder.KIND_PHOTO,
        ).first()
        if order and not order.completed_by.filter(pk=user.pk).exists():
            target_cache = self.context.setdefault("_photo_order_targets", {})
            target_key = (obj.config_id, user.pk, cutoff.date())
            if target_key not in target_cache:
                target_cache[target_key] = (
                    DrillInstructorMessage.objects.filter(
                        config_id=obj.config_id,
                        kind=DrillInstructorMessage.KIND_ACTIVITY,
                        workout__user_id=user.pk,
                        posted_at__gte=cutoff,
                    )
                    .exclude(replies__kind=DrillInstructorMessage.KIND_PHOTO)
                    .order_by("-posted_at")
                    .values_list("pk", flat=True)
                    .first()
                )
            if target_cache[target_key] == obj.pk:
                return "photo_order"
        # Ordinary logged workouts still get a photo reply. Echo and today's
        # photo order only change the label; they are not the only door.
        return "share"

    def get_replies(self, obj):
        if obj.parent_id is not None:
            return []  # replies themselves are never listed standalone
        # Uses the view's ordered Prefetch cache - no query per root.
        return DrillInstructorReplySerializer(obj.replies.all(), many=True, context=self.context).data

    def get_reacts(self, obj):
        return activity_reacts_payload(obj, self.context.get("request"))

    def get_persona_name(self, obj):
        persona = _persona_for_message(obj)
        return persona.name if persona else None

    def get_persona_tagline(self, obj):
        persona = _persona_for_message(obj)
        return persona.tagline if persona else None

    def get_persona_avatar(self, obj):
        persona = _persona_for_message(obj)
        return persona.avatar if persona else None

    def get_persona_theme_color(self, obj):
        persona = _persona_for_message(obj)
        return persona.theme_color if persona else None

    def get_persona_profile_picture(self, obj):
        persona = _persona_for_message(obj)
        return _persona_picture_url(persona) if persona else None

    def get_image(self, obj):
        """Photo post image - the authenticated endpoint, never the raw
        /media/ path (same privacy model as profile pictures; relative
        URL, see _persona_picture_url)."""
        return _message_image_url(obj)

    def get_author_name(self, obj):
        if obj.user_id is None:
            return None
        return obj.user.first_name or obj.user.username or None

    def get_author_profile_picture(self, obj):
        if obj.user_id is None:
            return None
        return user_picture_url(obj.user)

    def get_athlete_name(self, obj):
        user = getattr(obj.workout, "user", None)
        if user is None:
            return None
        return user.first_name or user.username or None

    def get_athlete_profile_picture(self, obj):
        user = getattr(obj.workout, "user", None)
        if user is None:
            return None
        return user_picture_url(user)

    def get_workout_user_id(self, obj):
        return getattr(obj.workout, "user_id", None)

    def get_athlete_echoes_held(self, obj):
        user_id = getattr(obj.workout, "user_id", None)
        if not user_id:
            return 0
        cache = self.context.setdefault("_echo_hold_counts", {})
        if user_id not in cache:
            from .echoes import LIVE_HOLDER_STATUSES, visible_echoes
            from .models import LegendEcho
            cache[user_id] = visible_echoes(LegendEcho.objects.filter(
                holder_id=user_id, status__in=LIVE_HOLDER_STATUSES,
            )).count()
        return cache[user_id]

    def get_echoes(self, obj):
        from .models import DrillInstructorMessage
        if obj.kind != DrillInstructorMessage.KIND_ACTIVITY or not obj.workout_id:
            return []
        workout = obj.workout
        if workout is None:
            return []
        originated = list(workout.echoes_originated.all())
        held = list(workout.echoes_held.all())
        chips = {}
        for echo in originated + held:
            if echo.config_id != obj.config_id or (echo.photo_required and not echo.image):
                continue
            role = "claimed" if echo.holder_workout_id == workout.id and echo.origin_workout_id != workout.id else "earned"
            image = reverse("drill-echo-picture", kwargs={"pk": echo.pk}) if echo.image else None
            chips[echo.id] = {
                "id": echo.id,
                "title": echo.title,
                "status": echo.status,
                "role": role,
                "image": image,
                "metric_label": self._echo_metric_label(echo),
            }
        return list(chips.values())

    @staticmethod
    def _echo_metric_label(echo):
        from .echoes import echo_sport_label
        unit = "km" if echo.metric == "distance" else "min"
        return f"{echo.metric_value:g} {unit} {echo_sport_label(echo.sport_type)}"

    @staticmethod
    def _point_in_competition(point, competition_id):
        """True when this Points row belongs to ``competition_id``.

        Same filter the Board uses (goal or award of that competition).
        A workout is scored independently in every challenge the athlete
        is in, so summing ``workout.points_set`` would leak Competition B
        onto Competition A's feed.
        """
        if competition_id is None:
            return False
        if point.goal_id and getattr(point.goal, "competition_id", None) == competition_id:
            return True
        if point.award_id and getattr(point.award, "competition_id", None) == competition_id:
            return True
        return False

    def _points_payload(self, obj):
        """(capped, raw, breakdown) from one walk of this workout's points."""
        cache = self.context.setdefault("_points_payload", {})
        key = obj.pk
        if key in cache:
            return cache[key]
        if obj.kind != DrillInstructorMessage.KIND_ACTIVITY or obj.workout_id is None:
            result = (None, None, [])
            cache[key] = result
            return result
        result = self._build_points_payload(obj)
        cache[key] = result
        return result

    def _slim_points(self, obj):
        if obj.kind != DrillInstructorMessage.KIND_ACTIVITY or obj.workout_id is None:
            return None, None
        competition_id = getattr(getattr(obj.config, "competition", None), "id", None)
        capped = raw = 0.0
        for point in obj.workout.points_set.all():
            if not self._point_in_competition(point, competition_id):
                continue
            capped += float(point.points_capped or 0)
            raw += float(point.points_raw or 0)
        return capped, raw

    def get_points_capped(self, obj):
        if self.context.get("slim"):
            return self._slim_points(obj)[0]
        return self._points_payload(obj)[0]

    def get_points_raw(self, obj):
        if self.context.get("slim"):
            return self._slim_points(obj)[1]
        return self._points_payload(obj)[1]

    @staticmethod
    def _num(value):
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _workout_inputs(self, workout):
        minutes = None
        duration = getattr(workout, "duration", None)
        if duration:
            minutes = round(float(duration.total_seconds()) / 60, 2)
            if minutes == int(minutes):
                minutes = int(minutes)
        user = getattr(workout, "user", None)
        km = self._num(getattr(workout, "distance", None))
        if workout.sport_type == "Steps":
            km = None
        return {
            "minutes": minutes,
            "kcal": self._num(getattr(workout, "kcal", None)),
            "km": km,
            "sport": workout.sport_type,
            "sport_factor": float(sport_factor(workout.sport_type)),
            "effort_factor": float(getattr(user, "scaling_kcal", 1) or 1),
            "distance_factor": float(getattr(user, "scaling_distance", 1) or 1),
        }

    @staticmethod
    def _cap_hit(goal, raw, capped):
        """Which floor/cap trimmed this row, or None if the full raw counted."""
        try:
            raw = float(raw or 0)
            capped = float(capped or 0)
        except (TypeError, ValueError):
            return None
        if raw - capped < 0.05:
            return None
        target = float(goal.goal or 0) or 1.0

        def as_points(metric_val):
            if metric_val is None:
                return None
            return float(metric_val) / target * 100.0

        floor_wo = as_points(goal.min_per_workout) or 0
        if capped < 0.05 and floor_wo and raw <= floor_wo + 0.05:
            return {
                "kind": "workout_min",
                "points": 0.0,
                "limit": float(goal.min_per_workout),
            }

        caps = []
        if goal.max_per_workout is not None:
            caps.append(("workout", as_points(goal.max_per_workout), float(goal.max_per_workout)))
        if goal.max_per_day is not None:
            caps.append(("day", as_points(goal.max_per_day), float(goal.max_per_day)))
        if goal.max_per_week is not None:
            caps.append(("week", as_points(goal.max_per_week), float(goal.max_per_week)))
        if not caps:
            return None
        applicable = [c for c in caps if c[1] is not None and c[1] < raw - 0.05]
        if not applicable:
            order = {"day": 0, "week": 1, "workout": 2}
            applicable = sorted(caps, key=lambda c: order.get(c[0], 9))
        kind, cap_pts, limit = min(applicable, key=lambda c: abs((c[1] or 0) - capped))
        return {"kind": kind, "points": round(capped, 2), "limit": limit, "cap_points": round(cap_pts or 0, 2)}

    def _goal_breakdown_row(self, goal, pts=0.0, raw=0.0, inputs=None, cap_hit=None):
        row = {
            "label": goal.name or "Goal",
            "kind": "goal",
            "points": pts,
            "raw": raw,
            "metric": goal.metric,
            "target": self._num(goal.goal),
            "period": goal.period,
            "min_per_workout": self._num(goal.min_per_workout),
            "max_per_workout": self._num(goal.max_per_workout),
            "min_per_day": self._num(goal.min_per_day),
            "max_per_day": self._num(goal.max_per_day),
            "min_per_week": self._num(goal.min_per_week),
            "max_per_week": self._num(goal.max_per_week),
            "count_steps_as_walks": bool(goal.count_steps_as_walks),
            "cap_hit": cap_hit,
        }
        if inputs:
            row.update(inputs)
        return row

    def get_points_breakdown(self, obj):
        # List pages (slim) skip the chip popup payload; retrieve still
        # returns it when the user taps the points chip.
        if self.context.get("slim"):
            return []
        return self._points_payload(obj)[2]

    def _build_points_payload(self, obj):
        """Per-goal / photo-bonus rows that make up the chip total.

        Every goal on this challenge is listed (0P if this workout did
        not score on it) so the chip popup can show a simple
        Exercise + Move + Photo = total. Goal rows include the rule
        (metric, target, period, min/max caps), this workout's inputs,
        the activity-type factor, and which cap fired if one did.
        """
        workout = obj.workout
        if workout is None:
            return None, None, []
        competition = getattr(obj.config, "competition", None)
        competition_id = getattr(competition, "id", None)
        scored = {}
        extras = []
        for point in workout.points_set.all():
            if not self._point_in_competition(point, competition_id):
                continue
            pts = float(point.points_capped or 0)
            raw = float(point.points_raw or 0)
            if point.award_id:
                label = point.award.name or "Bonus"
                if label == PHOTO_AWARD_NAME:
                    kind = "photo"
                elif label == ORDER_AWARD_NAME:
                    kind = "order"
                else:
                    kind = "award"
                extras.append({"label": label, "kind": kind, "points": pts, "raw": raw})
                continue
            if not point.goal_id:
                continue
            row = scored.get(point.goal_id)
            if row:
                row["points"] += pts
                row["raw"] += raw
            else:
                scored[point.goal_id] = self._goal_breakdown_row(point.goal, pts, raw)
        inputs = self._workout_inputs(workout)
        rows = []
        goals = list(competition.activitygoal_set.all()) if competition is not None else []
        for goal in goals:
            row = scored.pop(goal.id, None)
            if row is None:
                rows.append(self._goal_breakdown_row(goal, inputs=inputs))
                continue
            row.update(inputs)
            row["cap_hit"] = self._cap_hit(goal, row["raw"], row["points"])
            rows.append(row)
        for row in scored.values():
            row.update(inputs)
            rows.append(row)
        if not any(item.get("kind") == "photo" for item in extras):
            extras.append({
                "label": PHOTO_AWARD_NAME,
                "kind": "photo",
                "points": 0.0,
                "raw": 0.0,
            })
        rows.extend(extras)
        capped = 0.0
        raw_total = 0.0
        for row in rows:
            capped += float(row.get("points") or 0)
            raw_total += float(row.get("raw") or 0)
        return capped, raw_total, rows

    def get_order_ribbon(self, obj):
        if obj.kind != DrillInstructorMessage.KIND_ACTIVITY or obj.workout_id is None:
            return False
        workout = obj.workout
        start = getattr(workout, "start_datetime", None)
        if start is None:
            return False
        from django.utils import timezone as dj_tz
        today = dj_tz.localdate()
        local = dj_tz.localtime(start) if dj_tz.is_aware(start) else start
        if local.date() != today:
            return False
        cache = self.context.setdefault("_order_completers", {})
        cid = obj.config.competition_id
        if cid not in cache:
            from .models import DailyOrder
            order = (
                DailyOrder.objects.filter(config__competition_id=cid, date=today)
                .prefetch_related("completed_by")
                .first()
            )
            cache[cid] = {u.id for u in order.completed_by.all()} if order else set()
        return workout.user_id in cache[cid]

    def get_workout_summary(self, obj):
        from workouts.ski_distance import uses_downhill
        summary, _ = format_workout_summary(obj.workout, downhill=uses_downhill(obj.config.competition))
        return summary or None


class RoastCardSerializer(serializers.ModelSerializer):
    """One roasted photo for the Coach page's hot-or-not swipe box.

    Denormalised like the feed serializer: image URL, the coach's caption
    line, persona + competition context, the roasted athlete's first
    name, and the running tally (plus the caller's own vote).
    """

    image = serializers.SerializerMethodField()
    competition_name = serializers.CharField(source="config.competition.name", read_only=True)
    persona_name = serializers.SerializerMethodField()
    athlete_name = serializers.SerializerMethodField()
    hot_votes = serializers.IntegerField(read_only=True)
    not_votes = serializers.IntegerField(read_only=True)
    last_hot_at = serializers.DateTimeField(read_only=True, allow_null=True)
    # Emoji stamps on the thread this roast belongs to - the Hall of
    # Roasts badge (hot-or-not votes only exist inside the swipe game).
    react_count = serializers.IntegerField(read_only=True)
    # Thread root (the activity the roast reacts to) + its stamp rows:
    # lets the fullscreen hall viewer stamp without leaving the gallery.
    thread_id = serializers.SerializerMethodField()
    thread_reacts = serializers.SerializerMethodField()
    my_vote = serializers.SerializerMethodField()

    class Meta:
        model = DrillInstructorMessage
        fields = [
            "id",
            "body",
            "posted_at",
            "image",
            "competition_name",
            "persona_name",
            "athlete_name",
            "hot_votes",
            "not_votes",
            "last_hot_at",
            "react_count",
            "thread_id",
            "thread_reacts",
            "my_vote",
        ]
        read_only_fields = fields

    @staticmethod
    def _thread_root(obj):
        # Attached in bulk by the hall/roasts views; absent elsewhere.
        if obj.parent_id is None:
            return None
        return getattr(obj, "thread_root", None)

    def get_thread_id(self, obj):
        root = self._thread_root(obj)
        return root.pk if root else None

    def get_thread_reacts(self, obj):
        root = self._thread_root(obj)
        if root is None:
            return []
        return activity_reacts_payload(root, self.context.get("request"))

    def get_image(self, obj):
        return _message_image_url(obj)

    def get_persona_name(self, obj):
        persona = _persona_for_message(obj)
        return persona.name if persona else None

    def get_athlete_name(self, obj):
        # Standalone photo posts parent the roast to the photo (user is
        # the athlete). Activity-thread roasts hang under the workout
        # comment, so the original upload is a sibling photo reply.
        parent = obj.parent
        author = getattr(parent, "user", None)
        if author is None and parent is not None:
            photo = next(
                (m for m in parent.replies.all()
                 if m.kind == DrillInstructorMessage.KIND_PHOTO and m.user_id),
                None,
            )
            author = getattr(photo, "user", None) if photo else None
        if author is None:
            return None
        return author.first_name or author.username or None

    def get_my_vote(self, obj):
        # Uses the view's per-user Prefetch (to_attr) - no query per card.
        votes = getattr(obj, "my_votes", None)
        if votes is None:
            votes = list(obj.photo_votes.filter(user=self.context["request"].user))
        return votes[0].hot if votes else None  # True / False / None


class LegendEchoSerializer(serializers.ModelSerializer):
    """Public face of a Legend Echo on the feed."""

    origin_name = serializers.SerializerMethodField()
    origin_id = serializers.IntegerField(source="origin_user_id", read_only=True)
    holder_name = serializers.SerializerMethodField()
    holder_id = serializers.IntegerField(read_only=True)
    image = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    metric_label = serializers.SerializerMethodField()

    class Meta:
        model = LegendEcho
        fields = [
            "id", "title", "narrative", "power", "status", "metric", "metric_value",
            "metric_label", "sport_type", "chain_length", "defenses",
            "origin_name", "origin_id", "holder_name", "holder_id", "image",
            "can_delete",
            "created_at", "last_claimed_at", "immortalized_at",
        ]
        read_only_fields = fields

    def get_origin_name(self, obj):
        user = obj.origin_user
        return (user.first_name or user.username) if user else None

    def get_holder_name(self, obj):
        user = obj.holder
        return (user.first_name or user.username) if user else None

    def get_image(self, obj):
        if not obj.image:
            return None
        return reverse("drill-echo-picture", kwargs={"pk": obj.pk})

    def get_can_delete(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        competition = getattr(obj.config, "competition", None)
        return bool(competition and competition.owner_id == user.id)

    def get_metric_label(self, obj):
        from .echoes import echo_sport_label
        unit = "km" if obj.metric == "distance" else "min"
        return f"{obj.metric_value:g} {unit} {echo_sport_label(obj.sport_type)}"

