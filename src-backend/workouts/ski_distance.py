"""Downhill kilometres for ski sports.

``Workout.distance`` stays the session total (lifts included). Ski-week
screens, ski-week kilometre scoring, and ski-week coach text use
``downhill_km`` when an import recorded the descent lengths, and otherwise
the stored distance (the only figure on older rows). A non-ski challenge
keeps scoring ``distance``.
"""

SKI_SPORTS = ("AlpineSki", "Snowboard", "BackcountrySki", "NordicSki", "Snowshoe")

_LIFT = {"ascent", "lift", "uphill", "transport"}
_DISTANCE_KEYS = ("distance_meters", "distanceM", "distance_m", "distanceInMeters", "distance")


def _as_float(value):
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _chunk_metres(row):
    if not isinstance(row, dict):
        return None
    kind = str(row.get("kind") or row.get("type") or row.get("splitType") or "").lower()
    if kind in _LIFT:
        return None
    for key in _DISTANCE_KEYS:
        metres = _as_float(row.get(key))
        if metres is not None and metres > 0:
            return metres
    return None


def segment_downhill_km(payload):
    """Sum descent-segment lengths. One segment is the whole session, not a descent."""
    if not isinstance(payload, dict):
        return None
    rows = []
    for key in ("laps", "segments", "splitSummaries", "lapDTOs"):
        chunk = payload.get(key)
        if isinstance(chunk, list):
            rows.extend(chunk)
    lengths = [metres for metres in (_chunk_metres(row) for row in rows) if metres]
    if len(lengths) < 2:
        return None
    total = sum(lengths)
    if total >= 200:
        return round(total / 1000, 2)
    return round(total, 2)


def uses_downhill(competition):
    """True when this challenge is an enabled ski week."""
    from django.core.exceptions import ObjectDoesNotExist
    if competition is None:
        return False
    try:
        campaign = competition.skiweek
    except ObjectDoesNotExist:
        return False
    return bool(getattr(campaign, "enabled", False))


def downhill_km(workout):
    """Kilometres a ski-week surface should show for this workout."""
    if getattr(workout, "sport_type", None) not in SKI_SPORTS:
        return None
    recorded = getattr(workout, "downhill_km", None)
    if recorded not in (None, ""):
        return float(recorded)
    # Older rows only stored one distance. That figure is what every ski
    # surface shows until an import records a separate downhill length.
    if getattr(workout, "distance", None) not in (None, ""):
        return float(workout.distance)
    return 0.0
