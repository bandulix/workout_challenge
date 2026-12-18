"""Playful après meter copy. The phone never sends audio."""

DISCLAIMER = {
    "en": "Just for fun, not a real measurement. Never drive after drinking.",
    "de": "Nur zum Spaß, keine echte Messung. Nach Alkohol nicht fahren.",
}

VERDICTS = {
    "trace": {
        "en": "The sensor found cocoa and a rumour.",
        "de": "Der Sensor fand Kakao und ein Gerücht.",
    },
    "hut": {
        "en": "Hut air, with a hint of orange.",
        "de": "Hüttenluft, mit einem Hauch Orange.",
    },
    "apres": {
        "en": "The après has entered the chat.",
        "de": "Das Après hat den Chat betreten.",
    },
    "crown": {
        "en": "The crown is taking your name.",
        "de": "Die Krone notiert deinen Namen.",
    },
    "legend": {
        "en": "The mountain filed this under folklore.",
        "de": "Der Berg legt das unter Sagen ab.",
    },
}

# A shared post must never read like a clearance to drive.
_BANNED = (
    "safe to drive",
    "fit to drive",
    "ok to drive",
    "okay to drive",
    "you can drive",
    "dürfen fahren",
    "fahren erlaubt",
    "nüchtern genug",
)


class MeterError(ValueError):
    """A refusal the API can name without returning the exception text."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def compose_meter_post(name, reading, verdict_id, lang):
    """Server-built feed line. The client cannot supply the words."""
    language = "de" if str(lang or "").lower().startswith("de") else "en"
    lines = VERDICTS.get(verdict_id)
    if lines is None:
        raise MeterError("unknown verdict")
    try:
        value = round(float(reading), 2)
    except (TypeError, ValueError):
        raise MeterError("bad reading") from None
    if value < 0.05 or value > 3.5:
        raise MeterError("bad reading")
    who = (name or "Someone").strip() or "Someone"
    text = f"{who} · {value:.2f}‰ · {lines[language]}\n{DISCLAIMER[language]}"
    lowered = text.lower()
    if any(phrase in lowered for phrase in _BANNED):
        raise MeterError("banned")
    return text


def post_meter(campaign, user, reading, verdict_id, lang):
    from django.utils import timezone
    from drill_instructor.models import DrillInstructorConfig, DrillInstructorMessage

    config = DrillInstructorConfig.objects.filter(competition_id=campaign.competition_id).first()
    if config is None:
        raise MeterError("no coach")
    name = user.first_name or user.username or "Someone"
    body = compose_meter_post(name, reading, verdict_id, lang)
    message = DrillInstructorMessage(
        config=config,
        kind=DrillInstructorMessage.KIND_METER,
        user=user,
        body=body,
        posted_at=timezone.now(),
        success=True,
    )
    message.save()
    return message
