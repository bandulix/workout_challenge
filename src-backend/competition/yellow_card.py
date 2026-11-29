"""Yellow cards on a Sambuca log.

The vote base is every challenge member except the accused. The person
who raises the card is the first acknowledgement. Half of that base,
rounded up, upholds the card and drops the drink from scoring.
"""

import logging
import math
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import (
    YELLOW_CARD_OPEN_HOURS,
    SambucaEntry,
    SambucaYellowCard,
    SambucaYellowVote,
)
from .skiweek import KIND_SAMBUCA, SkiWeekError, as_aware, challenge_bounds

FALLBACK_VERDICT = (
    "{name}, you delightful Verräter. The hut has struck that Sambuca from the board."
)
REASON_MAX = 140
logger = logging.getLogger(__name__)


def acknowledgement_base(campaign, accused_id):
    """Members who may vote. The accused is not in the base."""
    return campaign.competition.user.exclude(pk=accused_id)


def votes_needed(base_count):
    """At least half the base, rounded up. A base of 3 needs 2, not 1."""
    count = int(base_count or 0)
    if count <= 0:
        return 1
    return math.ceil(count * 0.5)


def card_deadline(campaign, opened_at):
    """24 hours, or the end of the ski week, whichever comes first."""
    opened = as_aware(opened_at)
    _, week_end = challenge_bounds(campaign)
    return min(opened + timedelta(hours=YELLOW_CARD_OPEN_HOURS), week_end)


def _member_ids(campaign):
    return set(campaign.competition.user.values_list("pk", flat=True))


def countable_sips(qs):
    """Sambuca rows that still score. An upheld card removes the drink."""
    upheld = SambucaYellowCard.objects.filter(
        status=SambucaYellowCard.STATUS_UPHELD,
    ).values("entry_id")
    return qs.exclude(pk__in=upheld)


def raise_card(campaign, raiser, entry_id, reason=""):
    if raiser.pk not in _member_ids(campaign):
        raise SkiWeekError("Join the challenge before raising a card.", code="not_member", status=403)
    try:
        entry = SambucaEntry.objects.select_related("user").get(pk=entry_id, campaign=campaign)
    except SambucaEntry.DoesNotExist:
        raise SkiWeekError("That Sambuca is not on this ski week.", code="missing", status=404) from None
    if entry.kind != KIND_SAMBUCA:
        raise SkiWeekError("Only a Sambuca can be carded.", code="not_sambuca")
    if entry.user_id == raiser.pk:
        raise SkiWeekError("You can't card your own Sambuca.", code="self", status=403)
    if entry.yellow_cards.filter(status=SambucaYellowCard.STATUS_UPHELD).exists():
        raise SkiWeekError("That Sambuca is already off the board.", code="exists", status=409)
    if entry.yellow_cards.filter(status=SambucaYellowCard.STATUS_OPEN).exists():
        raise SkiWeekError("That Sambuca already has a card.", code="exists", status=409)
    text = str(reason or "").strip()
    if len(text) > REASON_MAX:
        raise SkiWeekError("Keep the reason short.", code="reason")
    now = timezone.now()
    deadline = card_deadline(campaign, now)
    if deadline <= now:
        raise SkiWeekError("The ski week is over.", code="closed", status=409)
    try:
        with transaction.atomic():
            card = SambucaYellowCard.objects.create(
                entry=entry,
                raiser=raiser,
                accused=entry.user,
                reason=text[:REASON_MAX],
                status=SambucaYellowCard.STATUS_OPEN,
                opened_at=now,
                closes_at=deadline,
            )
            SambucaYellowVote.objects.create(card=card, user=raiser)
    except IntegrityError:
        raise SkiWeekError("That Sambuca already has a card.", code="exists", status=409) from None
    upheld = _maybe_uphold(card)
    _notify_raised(card)
    if upheld:
        _notify_upheld(card)
        _enqueue_verdict(card)
    return card


def acknowledge(campaign, voter, card_id):
    if voter.pk not in _member_ids(campaign):
        raise SkiWeekError("Join the challenge before voting.", code="not_member", status=403)
    try:
        card = (
            SambucaYellowCard.objects.select_related("entry", "accused", "raiser")
            .get(pk=card_id, entry__campaign=campaign)
        )
    except SambucaYellowCard.DoesNotExist:
        raise SkiWeekError("That card is not on this ski week.", code="missing", status=404) from None
    expire_card_if_due(card)
    card.refresh_from_db()
    if card.status != SambucaYellowCard.STATUS_OPEN:
        raise SkiWeekError("That card is already closed.", code="closed", status=409)
    if voter.pk == card.accused_id:
        raise SkiWeekError("You can't acknowledge a card against yourself.", code="accused", status=403)
    if voter.pk not in set(acknowledgement_base(campaign, card.accused_id).values_list("pk", flat=True)):
        raise SkiWeekError("You are not in this vote.", code="not_member", status=403)
    try:
        with transaction.atomic():
            SambucaYellowVote.objects.create(card=card, user=voter)
    except IntegrityError:
        raise SkiWeekError("You already acknowledged this card.", code="voted", status=409) from None
    upheld = _maybe_uphold(card)
    if upheld:
        _notify_upheld(card)
        _enqueue_verdict(card)
    return card


def _maybe_uphold(card):
    card.refresh_from_db()
    if card.status != SambucaYellowCard.STATUS_OPEN:
        return False
    base = acknowledgement_base(card.entry.campaign, card.accused_id).count()
    acks = card.votes.count()
    if acks < votes_needed(base):
        return False
    now = timezone.now()
    updated = SambucaYellowCard.objects.filter(
        pk=card.pk, status=SambucaYellowCard.STATUS_OPEN,
    ).update(status=SambucaYellowCard.STATUS_UPHELD, resolved_at=now)
    if not updated:
        return False
    card.status = SambucaYellowCard.STATUS_UPHELD
    card.resolved_at = now
    from custom_user.point_recalc import bump_stats_generation
    bump_stats_generation([card.entry.campaign.competition_id])
    return True


def expire_card_if_due(card, now=None):
    now = as_aware(now)
    if card.status != SambucaYellowCard.STATUS_OPEN:
        return False
    if card.closes_at > now:
        return False
    SambucaYellowCard.objects.filter(
        pk=card.pk, status=SambucaYellowCard.STATUS_OPEN,
    ).update(status=SambucaYellowCard.STATUS_EXPIRED, resolved_at=now)
    card.status = SambucaYellowCard.STATUS_EXPIRED
    return True


def expire_campaign_cards(campaign, now=None):
    now = as_aware(now)
    return SambucaYellowCard.objects.filter(
        entry__campaign=campaign,
        status=SambucaYellowCard.STATUS_OPEN,
        closes_at__lte=now,
    ).update(status=SambucaYellowCard.STATUS_EXPIRED, resolved_at=now)


def expire_due_cards(now=None):
    now = as_aware(now)
    due = SambucaYellowCard.objects.filter(
        status=SambucaYellowCard.STATUS_OPEN, closes_at__lte=now,
    )
    count = due.update(status=SambucaYellowCard.STATUS_EXPIRED, resolved_at=now)
    return {"expired": count}


def latest_card(entry):
    cards = list(entry.yellow_cards.all())
    if not cards:
        return None
    return max(cards, key=lambda row: (row.opened_at, row.pk))


def sip_rows(campaign, day, viewer_id):
    """Every Sambuca logged on this resort day, including a discounted one."""
    expire_campaign_cards(campaign)
    entries = (
        SambucaEntry.objects.filter(campaign=campaign, resort_day=day, kind=KIND_SAMBUCA)
        .select_related("user")
        .prefetch_related("yellow_cards", "yellow_cards__votes", "yellow_cards__raiser")
        .order_by("-logged_at", "-id")
    )
    rows = []
    for entry in entries:
        card = latest_card(entry)
        rows.append({
            "id": entry.id,
            "user_id": entry.user_id,
            "username": entry.user.username,
            "name": entry.user.first_name or entry.user.username,
            "amount": entry.amount,
            "logged_at": entry.logged_at.isoformat(),
            "discounted": bool(card and card.status == SambucaYellowCard.STATUS_UPHELD),
            "card": card_public(card, viewer_id) if card else None,
        })
    return rows


def card_public(card, viewer_id):
    if card is None:
        return None
    base = acknowledgement_base(card.entry.campaign, card.accused_id).count()
    acks = card.votes.count()
    return {
        "id": card.id,
        "status": card.status,
        "reason": card.reason,
        "raiser_id": card.raiser_id,
        "raiser_name": card.raiser.first_name or card.raiser.username,
        "acks": acks,
        "needed": votes_needed(base),
        "base": base,
        "voted": card.votes.filter(user_id=viewer_id).exists() if viewer_id else False,
        "closes_at": card.closes_at.isoformat(),
    }


def _notify_raised(card):
    name = card.accused.first_name or card.accused.username or "Someone"
    raiser = card.raiser.first_name or card.raiser.username or "Someone"
    body = f"{raiser} raised a yellow card on {name}'s Sambuca."
    if card.reason:
        body = f"{body} {card.reason}"
    _announce(card, body, tag="raised")


def _notify_upheld(card):
    name = card.accused.first_name or card.accused.username or "Someone"
    _announce(card, f"The yellow card on {name}'s Sambuca was upheld.", tag="upheld")


def _announce(card, body, tag):
    campaign = card.entry.campaign
    url = f"/competition/{campaign.competition_id}?tab=feed"
    try:
        from push_notifications.sender import send_push_to_user
    except Exception:
        send_push_to_user = None
    title = f"Skiwoche · {campaign.resort_name or 'Yellow card'}"
    for participant in campaign.competition.user.all():
        if send_push_to_user is None:
            break
        try:
            send_push_to_user(
                participant,
                title=title[:80],
                body=body[:180],
                url=url,
                tag=f"yellow-{card.pk}-{tag}",
                category="skiweek",
                cooldown_seconds=60,
                cooldown_key=f"yellow-push:{participant.pk}:{card.pk}:{tag}",
            )
        except Exception:
            logger.warning("Yellow card push failed for user %s", participant.pk, exc_info=True)
            continue
    try:
        from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage
        from drill_instructor.tasks import _post_coach_line
        config = DrillInstructorConfig.objects.filter(competition_id=campaign.competition_id).first()
        if config is not None and tag == "raised":
            _post_coach_line(config, DrillInstructorMessage.KIND_SKIWEEK, body, send_push=False)
    except Exception:
        logger.warning("Yellow card feed line failed for card %s", card.pk, exc_info=True)


def _enqueue_verdict(card):
    try:
        from competition.tasks import post_yellow_card_verdict
        post_yellow_card_verdict.delay(card.pk)
    except Exception:
        post_verdict(card.pk)


def post_verdict(card_id, generator=None):
    """Coach line after an upheld card. A failed model still posts Verräter."""
    from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage
    from drill_instructor.tasks import _post_coach_line

    card = (
        SambucaYellowCard.objects.select_related("accused", "entry__campaign")
        .filter(pk=card_id, status=SambucaYellowCard.STATUS_UPHELD)
        .first()
    )
    if card is None or card.message_id:
        return None
    campaign = card.entry.campaign
    config = DrillInstructorConfig.objects.select_related("persona").filter(
        competition_id=campaign.competition_id,
    ).first()
    name = card.accused.first_name or card.accused.username or "Athlete"
    persona_name = "Coach"
    language = "en"
    system_prompt = "You are a playful drill instructor at a ski hut."
    if config is not None and config.persona_id:
        persona_name = config.persona.name or persona_name
        language = config.persona.language or language
        system_prompt = config.persona.system_prompt or system_prompt
    fallback = f"{persona_name}: " + FALLBACK_VERDICT.format(name=name)
    body = None
    error = ""
    if generator is not None:
        try:
            body = generator(name)
        except Exception:
            body = None
    elif config is not None:
        try:
            from drill_instructor.llm_client import generate_message
            prompt = (
                f"Write one or two short sentences. Playfully call {name} a Verräter "
                "because the group struck a Sambuca they logged off the board. "
                "Use the word Verräter. Keep it light. No slurs, no threats, "
                "and do not tell anyone to drink."
            )
            body, error = generate_message(
                system_prompt=system_prompt,
                user_prompt=prompt,
                language=language,
                require_athlete_name=False,
                max_tokens=120,
            )
        except Exception as exc:
            body, error = None, str(exc)
    if not body or "Verräter" not in body:
        body = fallback
        error = error or "fallback"
    if config is None:
        return None
    message = _post_coach_line(
        config, DrillInstructorMessage.KIND_SKIWEEK, body, llm_error=error or "", send_push=False,
    )
    SambucaYellowCard.objects.filter(pk=card.pk, message_id__isnull=True).update(message_id=message.pk)
    return message
