"""Yesterday's Sambuca crown, as one feed post with a new king portrait."""

import logging
import random
from datetime import timedelta

from django.db import IntegrityError, transaction

logger = logging.getLogger(__name__)

PLATINUM_NIGHTS = 3

PLATINUM_STYLES = (
    ("platinum-ice", "a platinum sovereign in an ice throne room, platinum crown, cool regal light"),
    ("platinum-marble", "a platinum sovereign against white marble, platinum crown, soft regal portrait"),
    ("platinum-night", "a platinum sovereign under a silver moon, platinum crown, midnight portrait"),
    ("platinum-mirror", "a platinum sovereign in a mirrored hall, platinum crown, bright regal light"),
)

KING_STYLES = (
    ("medieval", "a medieval king in a stone hall, gold crown, oil-painting light"),
    ("space", "a space king in a starlit throne room, gold crown, cinematic portrait"),
    ("disco", "a disco king under a mirror ball, gold crown, 1970s portrait"),
    ("alpine", "an alpine hut king beside carved wood, gold crown, warm lamp light"),
    ("baroque", "a baroque king in a gilded frame, gold crown, rich velvet"),
    ("jazz", "a jazz-club king under a spotlight, gold crown, smoky portrait"),
    ("pirate", "a pirate king on a lantern-lit deck, gold crown, painted portrait"),
    ("neon", "a neon-city king at night, gold crown, sharp portrait light"),
)

PLATINUM_LINES = {
    "en": "Platinum. {names} held the crown three nights running.",
    "de": "Platin. {names} hat die Krone drei Nächte hintereinander.",
}

LINES = {
    "en": {
        1: "{names} wore yesterday's crown.",
        2: "Two nights running. {names} kept the crown.",
        3: "Three in a row. A little dynasty is starting for {names}.",
        4: "{n} nights straight. The crown has {names}'s name on it.",
    },
    "de": {
        1: "{names} trug gestern die Krone.",
        2: "Zwei Nächte hintereinander. {names} hat die Krone noch.",
        3: "Drei in Folge. {names} gründet eine Dynastie.",
        4: "{n} Nächte am Stück. {names} kann gleich in der Krone schlafen.",
    },
}


def crown_streak(campaign, user_id, day):
    """Consecutive crown days ending on ``day``. A gap resets the count. Ties count."""
    from .models import SambucaCrown

    count = 0
    cursor = day
    while SambucaCrown.objects.filter(
        settlement__campaign=campaign,
        settlement__resort_day=cursor,
        user_id=user_id,
    ).exists():
        count += 1
        cursor -= timedelta(days=1)
        if count > 60:
            break
    return count


def is_platinum(streak):
    return int(streak or 0) >= PLATINUM_NIGHTS


def crown_marks(campaign, day):
    """``user_id`` to ``crown`` or ``platinum`` for the holders of ``day``.

    The streak is :func:`crown_streak`: ties count, a missed day resets it.
    """
    from .models import SambucaCrown

    holders = SambucaCrown.objects.filter(
        settlement__campaign=campaign,
        settlement__resort_day=day,
        settlement__winning_count__gt=0,
    ).values_list("user_id", flat=True)
    marks = {}
    for user_id in holders:
        streak = crown_streak(campaign, user_id, day)
        if streak <= 0:
            continue
        marks[user_id] = "platinum" if is_platinum(streak) else "crown"
    return marks


def choose_style(previous, *, platinum=False):
    pool = PLATINUM_STYLES if platinum else KING_STYLES
    options = [row for row in pool if row[0] != previous] or list(pool)
    return random.choice(options)


def style_prompt(slug):
    return dict(PLATINUM_STYLES).get(slug) or dict(KING_STYLES).get(slug) or KING_STYLES[0][1]


def _join(names, language):
    if not names:
        return "The crew" if language != "de" else "Die Runde"
    if len(names) == 1:
        return names[0]
    glue = " und " if language == "de" else " and "
    if len(names) == 2:
        return glue.join(names)
    return ", ".join(names[:-1]) + glue + names[-1]


def crown_caption(names, streaks, language):
    pairs = list(zip(names, streaks or [], strict=False))
    platinum = [name for name, streak in pairs if is_platinum(streak)]
    if platinum:
        catalog = PLATINUM_LINES.get(language) or PLATINUM_LINES["en"]
        return catalog.format(names=_join(platinum, language))
    catalog = LINES.get(language) or LINES["en"]
    best = max(streaks or [1])
    key = best if best in (1, 2, 3) else 4
    line = catalog[key].format(names=_join(names, language), n=best)
    return line


def _previous_style(campaign, day):
    from .models import CrownFeedPost
    previous = (
        CrownFeedPost.objects.filter(campaign=campaign, resort_day__lt=day)
        .exclude(style="")
        .order_by("-resort_day")
        .first()
    )
    return previous.style if previous else ""


def ensure_crown_post(settlement, *, painter=None):
    """Post the crown once. Image work is optional and must not block the line."""
    from drill_instructor.models import DrillInstructorMessage
    from drill_instructor.tasks import _post_coach_line

    from .skiweek import _active_coach

    winners = list(settlement.crowns.select_related("user"))
    if not winners or settlement.winning_count <= 0:
        return None
    config = _active_coach(settlement.campaign)
    if config is None:
        return None
    language = (config.persona.language if config.persona_id else None) or "en"
    users = [row.user for row in winners]
    names = [user.first_name or user.username for user in users]
    streaks = [crown_streak(settlement.campaign, user.id, settlement.resort_day) for user in users]
    body = crown_caption(names, streaks, language)
    style_slug, _prompt = choose_style(
        _previous_style(settlement.campaign, settlement.resort_day),
        platinum=any(is_platinum(streak) for streak in streaks),
    )
    from .models import CrownFeedPost
    try:
        with transaction.atomic():
            post, _created = CrownFeedPost.objects.get_or_create(
                campaign=settlement.campaign,
                resort_day=settlement.resort_day,
                defaults={"style": style_slug},
            )
    except IntegrityError:
        post = CrownFeedPost.objects.get(campaign=settlement.campaign, resort_day=settlement.resort_day)
    if post.message_id:
        return post
    if not post.style:
        post.style = style_slug
        post.save(update_fields=["style"])
    message = _post_coach_line(config, DrillInstructorMessage.KIND_SKIWEEK, body, send_push=False)
    post.message_id = message.pk
    post.save(update_fields=["message_id"])
    if not message.image:
        if painter is not None:
            paint_crown_portrait(post.pk, painter=painter)
        else:
            from competition.tasks import paint_crown_portrait_task
            paint_crown_portrait_task.delay(post.pk)
    return post


def crown_gallery(campaign, now=None, days=3):
    """The last few resort days, newest first, for this challenge's members only."""
    from django.urls import reverse
    from django.utils import timezone

    from drill_instructor.models import DrillInstructorMessage

    from .models import CrownFeedPost, SambucaSettlement
    from .skiweek import resort_day

    today = resort_day(
        now or timezone.now(),
        campaign.timezone,
        campaign.day_cutoff_hour,
    )
    start = campaign.competition.start_date
    end = campaign.competition.end_date
    wanted = []
    for offset in range(1, days + 1):
        day = today - timedelta(days=offset)
        if start <= day <= end:
            wanted.append(day)
    member_ids = set(campaign.competition.user.values_list("id", flat=True))
    member_ids.add(campaign.competition.owner_id)
    settlements = {
        row.resort_day: row
        for row in SambucaSettlement.objects.filter(
            campaign=campaign, resort_day__in=wanted,
        ).prefetch_related("crowns__user")
    }
    posts = {
        row.resort_day: row
        for row in CrownFeedPost.objects.filter(campaign=campaign, resort_day__in=wanted)
    }
    message_ids = [post.message_id for post in posts.values() if post.message_id]
    messages = {
        row.pk: row
        for row in DrillInstructorMessage.objects.filter(pk__in=message_ids).select_related("config")
    }
    gallery = []
    for day in wanted:
        settlement = settlements.get(day)
        post = posts.get(day)
        message = messages.get(post.message_id) if post and post.message_id else None
        image = None
        if message is not None and message.image and message.config_id:
            if message.config.competition_id == campaign.competition_id:
                image = reverse("drill-message-picture", kwargs={"pk": message.pk})
        champions = []
        if settlement is not None and settlement.winning_count > 0:
            for crown in settlement.crowns.all():
                if crown.user_id not in member_ids:
                    continue
                user = crown.user
                champions.append({
                    "user_id": user.id,
                    "name": user.first_name or user.username or "Athlete",
                })
        gallery.append({
            "resort_day": day.isoformat(),
            "style": post.style if post and post.style else None,
            "image": image,
            "champions": champions,
        })
    return gallery


def paint_crown_portrait(post_id, painter=None):
    """Attach a brand-new portrait. A missing photo or a failed model leaves the line."""
    from django.core.files.base import ContentFile

    from drill_instructor.models import DrillInstructorMessage

    from .models import CrownFeedPost

    post = CrownFeedPost.objects.filter(pk=post_id).select_related("campaign").first()
    if post is None or not post.message_id:
        return None
    message = DrillInstructorMessage.objects.filter(pk=post.message_id).first()
    if message is None or message.image:
        return message
    settlement = post.campaign.settlements.filter(resort_day=post.resort_day).first()
    if settlement is None:
        return message
    paths = []
    for crown in settlement.crowns.select_related("user"):
        picture = crown.user.profile_picture
        if picture:
            try:
                paths.append(picture.path)
            except Exception:
                logger.info("Crown portrait skipped a profile picture", exc_info=True)
    if not paths:
        return message
    prompt = style_prompt(post.style)
    if str(post.style).startswith("platinum"):
        prompt = (
            f"Edit the person in this photo into {prompt}. "
            "One regal portrait, platinum crown, no coach, no extra people, no text."
        )
    else:
        prompt = (
            f"Edit the person in this photo into {prompt}. "
            "One royal portrait, gold crown, no extra people, no text."
        )
    data = None
    if painter is not None:
        data = painter(paths, prompt)
    else:
        from drill_instructor.llm_client import check_image_edit_capability, generate_roast_image
        model = check_image_edit_capability()
        if model:
            data, _error = generate_roast_image(paths[0], prompt, model, extra_image_paths=paths[1:])
    if not data:
        return message
    message.image.save(f"crown-{post.pk}-{post.style}.png", ContentFile(data), save=True)
    return message
