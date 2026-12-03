"""Scheduled duel housekeeping. Beat runs this under supervisord."""

import logging

from workout_challenge.celery import app, is_task_already_executing

logger = logging.getLogger(__name__)


@app.task(bind=True, max_retries=0, time_limit=300, soft_time_limit=270)
def settle_skiweek_crowns(self):
    if is_task_already_executing("settle_skiweek_crowns"):
        return {"skipped": True}
    from competition.skiweek import post_due_teasers, resort_day, settle_due_crowns
    from competition.ski_photos import coronate_if_ready
    from competition.models import SambucaSettlement, SkiWeekCampaign
    from django.utils import timezone
    try:
        crowns = settle_due_crowns()
        from competition.crown_feed import ensure_crown_post
        from competition.models import SambucaSettlement as SettledCrown
        for settlement_id in crowns.get("ids") or []:
            settlement = SettledCrown.objects.filter(pk=settlement_id).first()
            if settlement is None:
                continue
            try:
                ensure_crown_post(settlement)
            except Exception:
                logger.warning("Crown feed post skipped for settlement %s", settlement_id, exc_info=True)
        teasers = post_due_teasers()
        portraits = 0
        now = timezone.now()
        for campaign in SkiWeekCampaign.objects.filter(enabled=True):
            yesterday = resort_day(now, campaign.timezone, campaign.day_cutoff_hour)
            from datetime import timedelta
            yesterday = yesterday - timedelta(days=1)
            settlement = SambucaSettlement.objects.filter(campaign=campaign, resort_day=yesterday).first()
            if settlement is None:
                continue
            try:
                if coronate_if_ready(campaign, settlement) is not None:
                    portraits += 1
            except Exception:
                logger.warning("Ski coronation skipped for campaign %s", campaign.pk, exc_info=True)
        from competition.yellow_card import expire_due_cards
        expired = expire_due_cards(now)
        return {**crowns, **teasers, "portraits": portraits, **expired}
    except Exception:
        logger.exception("Ski week crown settle failed")
        return {"settled": 0}


@app.task(bind=True, max_retries=0, time_limit=240, soft_time_limit=210)
def paint_crown_portrait_task(self, post_id):
    """King portrait for one crown post. The feed line is already saved."""
    from competition.crown_feed import paint_crown_portrait
    try:
        paint_crown_portrait(post_id)
    except Exception:
        logger.exception("Crown portrait failed for post %s", post_id)


@app.task(bind=True, max_retries=1, default_retry_delay=30, time_limit=120, soft_time_limit=90)
def post_yellow_card_verdict(self, card_id):
    """Coach reaction after a yellow card is upheld. A dead model still posts."""
    from competition.yellow_card import post_verdict
    try:
        post_verdict(card_id)
    except Exception:
        logger.exception("Yellow card verdict failed for %s", card_id)


@app.task(bind=True, max_retries=0, time_limit=240, soft_time_limit=210)
def finish_ski_card(self, card_id):
    """Coach edit for one ski photo. The upload request must not wait on it."""
    from competition.ski_photos import apply_live_edit
    try:
        apply_live_edit(card_id)
    except Exception:
        logger.exception("Ski card edit failed for %s", card_id)


@app.task(bind=True, max_retries=0, time_limit=120)
def settle_duels(self):
    """Duels are gone. The old beat row may still call this; it does nothing."""
    return {"removed": True}
