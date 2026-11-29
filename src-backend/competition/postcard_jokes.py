"""Lighthearted hut-postcard lines. Facts only, no scolding."""

from django.db.models import Sum

TITLES = (
    (0, {"en": "Sambuca Rookie", "de": "Sambuca-Greenhorn"}),
    (1, {"en": "First-Glass Diplomat", "de": "Erstglas-Diplomat"}),
    (3, {"en": "Grappa-Gate Survivor", "de": "Grappa-Gate-Überlebende"}),
    (6, {"en": "Hut Legend", "de": "Hüttenlegende"}),
)


def _language(code):
    return "de" if str(code or "").lower().startswith("de") else "en"


def upheld_lookup(model):
    """How to ignore a struck Sambuca, once the yellow-card relation exists."""
    names = {rel.get_accessor_name() for rel in model._meta.related_objects}
    for accessor in ("yellow_cards", "yellow_card"):
        if accessor in names:
            return {f"{accessor}__status": "upheld"}
    return None


def scored_sips(qs):
    """Drop a Sambuca the group has already struck off, once that vote exists.

    Match by entry id. Joining the card table would count a sip twice when
    an expired card and a later card both point at it.
    """
    if not upheld_lookup(qs.model):
        return qs
    from .yellow_card import countable_sips
    return countable_sips(qs)


def _sum(qs):
    return int(scored_sips(qs).aggregate(total=Sum("amount"))["total"] or 0)


def title_for(day_count, language):
    lang = _language(language)
    chosen = TITLES[0][1][lang]
    for minimum, names in TITLES:
        if day_count >= minimum:
            chosen = names[lang]
    return chosen


def hydration_line(sambuca, water, language):
    lang = _language(language)
    if lang == "de":
        if sambuca <= 0 and water > 0:
            return "Hydrationsindex: Training für den Ernstfall."
        if water <= 0:
            return "Hydrationsindex: der Schnee hat angerufen."
        if water >= sambuca:
            return "Hydrationsindex: verdächtig vernünftig."
        return "Hydrationsindex: ein Glas guter Vorsätze."
    if sambuca <= 0 and water > 0:
        return "Hydration index: training for the main event."
    if water <= 0:
        return "Hydration index: the snow called."
    if water >= sambuca:
        return "Hydration index: suspiciously responsible."
    return "Hydration index: a glass of good intentions."


def joke_for(campaign, user, day, language="en"):
    """Counts for one postcard. Week means the whole ski week, not the calendar week."""
    from .models import SambucaEntry

    lang = _language(language)
    start = campaign.competition.start_date
    end = campaign.competition.end_date
    base = SambucaEntry.objects.filter(campaign=campaign)
    sambuca = base.filter(kind=SambucaEntry.KIND_SAMBUCA)
    water = base.filter(kind=SambucaEntry.KIND_WATER)
    user_id = getattr(user, "pk", None)
    day_n = _sum(sambuca.filter(user_id=user_id, resort_day=day)) if user_id else 0
    week_n = _sum(sambuca.filter(user_id=user_id, resort_day__gte=start, resort_day__lte=end)) if user_id else 0
    group_n = _sum(sambuca.filter(resort_day=day))
    water_n = _sum(water.filter(user_id=user_id, resort_day=day)) if user_id else 0
    title = title_for(day_n, lang)
    if lang == "de":
        line = f"{day_n} heute · {week_n} diese Woche · die Hütte {group_n}"
    else:
        line = f"{day_n} today · {week_n} this week · the hut {group_n}"
    hydration = hydration_line(day_n, water_n, lang)
    return {
        "title": title,
        "line": line,
        "hydration": hydration,
        "caption": f"{title}. {line}. {hydration}",
        "day": day_n,
        "week": week_n,
        "group": group_n,
        "water": water_n,
    }
