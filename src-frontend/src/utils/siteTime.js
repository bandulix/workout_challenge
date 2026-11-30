/** Wall-clock helpers for the site timezone from TIME_ZONE.

The phone's own zone is only the fallback until the server tells us
which zone the installation is set to. Workout clocks, feed days, and
the coach's "today" all use that site zone.
*/

const ZONE_RE = /^[A-Za-z0-9_+\-/]{1,64}$/;

function acceptZone(value) {
    const raw = String(value || "").trim();
    if (!ZONE_RE.test(raw) || raw.includes("${")) return "";
    try {
        Intl.DateTimeFormat(undefined, {timeZone: raw}).format(new Date());
        return raw;
    } catch {
        return "";
    }
}

function runtimeZone() {
    if (typeof window === "undefined") return "";
    return acceptZone(window.RUNTIME_CONFIG?.TIME_ZONE);
}

let siteZone = runtimeZone();

export function setSiteTimeZone(value) {
    const next = acceptZone(value);
    if (next) siteZone = next;
    return siteZone;
}

export function getSiteTimeZone() {
    if (siteZone) return siteZone;
    try {
        return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    } catch {
        return "UTC";
    }
}

export function zonedParts(date, timeZone = getSiteTimeZone()) {
    const instant = date instanceof Date ? date : new Date(date);
    if (Number.isNaN(instant.getTime())) return null;
    const fmt = new Intl.DateTimeFormat("en-GB", {
        timeZone,
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        weekday: "short",
        hourCycle: "h23",
    });
    const bag = {};
    for (const part of fmt.formatToParts(instant)) {
        if (part.type !== "literal") bag[part.type] = part.value;
    }
    const hour = bag.hour === "24" ? "00" : bag.hour;
    return {
        year: bag.year,
        month: bag.month,
        day: bag.day,
        hour,
        minute: bag.minute,
        second: bag.second,
        weekday: bag.weekday,
    };
}

export function calendarKey(date, timeZone = getSiteTimeZone()) {
    const parts = zonedParts(date, timeZone);
    if (!parts) return "";
    return `${parts.year}-${parts.month}-${parts.day}`;
}

export function clockHHMM(date, timeZone = getSiteTimeZone()) {
    const parts = zonedParts(date, timeZone);
    if (!parts) return "";
    return `${parts.hour}:${parts.minute}`;
}

export function zoneOffset(date, timeZone = getSiteTimeZone()) {
    const instant = date instanceof Date ? date : new Date(date);
    const parts = zonedParts(instant, timeZone);
    if (!parts) return "+00:00";
    const wallAsUtc = Date.UTC(
        Number(parts.year), Number(parts.month) - 1, Number(parts.day),
        Number(parts.hour), Number(parts.minute), Number(parts.second),
    );
    const minutes = Math.round((wallAsUtc - instant.getTime()) / 60000);
    const sign = minutes >= 0 ? "+" : "-";
    const abs = Math.abs(minutes);
    const hh = String(Math.floor(abs / 60)).padStart(2, "0");
    const mm = String(abs % 60).padStart(2, "0");
    return `${sign}${hh}:${mm}`;
}

export function wallStamp(date, timeZone = getSiteTimeZone()) {
    const parts = zonedParts(date, timeZone);
    if (!parts) return "";
    return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}:${parts.second}`;
}

function noonUtc(key) {
    const [year, month, day] = key.split("-").map(Number);
    return new Date(Date.UTC(year, month - 1, day, 12));
}

export function daysBetweenKeys(later, earlier) {
    if (!later || !earlier) return null;
    return Math.round((noonUtc(later) - noonUtc(earlier)) / 86400000);
}
