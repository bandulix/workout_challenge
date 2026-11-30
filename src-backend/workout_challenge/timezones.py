"""The site timezone comes from TIME_ZONE. A blank value, or a compose
placeholder podman-compose failed to expand, stays on Europe/London.
"""

import pytz

DEFAULT_TIME_ZONE = "Europe/London"


def resolve_time_zone(raw):
    text = (raw or "").strip()
    if not text or "${" in text:
        return DEFAULT_TIME_ZONE
    try:
        pytz.timezone(text)
    except pytz.UnknownTimeZoneError:
        return DEFAULT_TIME_ZONE
    return text
