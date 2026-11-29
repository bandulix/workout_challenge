// Resort-local hours when the Après meter is on the bar.
// From 17:00 until 04:00 the next morning. Change these two numbers.
export const METER_FROM_HOUR = 17;
export const METER_UNTIL_HOUR = 4;

// How fast a real blow, or a held button, fills the ring.
export const BLOW_FILL_PER_SEC = 0.65;
export const BLOW_RMS_THRESHOLD = 0.08;
export const BLOW_DECAY_PER_SEC = 0.4;

const VERDICT_ORDER = ["trace", "hut", "apres", "crown", "legend"];

export function hourInTimeZone(date, timeZone) {
    const when = date instanceof Date ? date : new Date(date);
    try {
        const hour = new Intl.DateTimeFormat("en-GB", {
            timeZone: timeZone || "Europe/Zurich",
            hour: "numeric",
            hourCycle: "h23",
        }).format(when);
        return Number(hour);
    } catch {
        return when.getHours();
    }
}

export function meterIsOpen(date, timeZone, fromHour = METER_FROM_HOUR, untilHour = METER_UNTIL_HOUR) {
    const hour = hourInTimeZone(date, timeZone);
    if (!Number.isFinite(hour)) return false;
    if (fromHour === untilHour) return true;
    if (fromHour < untilHour) return hour >= fromHour && hour < untilHour;
    return hour >= fromHour || hour < untilHour;
}

function mulberry32(seed) {
    let a = seed >>> 0;
    return function next() {
        a |= 0;
        a = (a + 0x6D2B79F5) | 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

export function hashSeed(text) {
    let h = 2166136261;
    const raw = String(text || "");
    for (let i = 0; i < raw.length; i += 1) {
        h ^= raw.charCodeAt(i);
        h = Math.imul(h, 16777619);
    }
    return h >>> 0;
}

/**
 * Toy après reading in per mille. Seeded by the resort-day Sambuca
 * count plus a per-blow seed. This is not a blood-alcohol estimate.
 * The floor stays above zero so a low result is still a joke, never
 * a clean bill of health.
 */
export function meterReading(sambucaCount, seed) {
    const drinks = Math.max(0, Number(sambucaCount) || 0);
    const unit = mulberry32(typeof seed === "number" ? seed : hashSeed(seed))();
    const raw = 0.08 + drinks * 0.2 + unit * (0.12 + Math.min(drinks, 8) * 0.04);
    const clamped = Math.min(3.2, Math.max(0.05, raw));
    return Math.round(clamped * 100) / 100;
}

export function verdictKey(reading) {
    const value = Number(reading) || 0;
    if (value < 0.25) return "trace";
    if (value < 0.55) return "hut";
    if (value < 1.0) return "apres";
    if (value < 1.6) return "crown";
    return "legend";
}

export function verdictKeys() {
    return VERDICT_ORDER.slice();
}

export function nextMicProgress(progress, level, dt, {
    threshold = BLOW_RMS_THRESHOLD,
    fillPerSec = BLOW_FILL_PER_SEC,
    decayPerSec = BLOW_DECAY_PER_SEC,
} = {}) {
    const step = Math.max(0, Number(dt) || 0);
    const current = Math.max(0, Math.min(1, Number(progress) || 0));
    if (Number(level) >= threshold) return Math.min(1, current + step * fillPerSec);
    return Math.max(0, current - step * decayPerSec);
}

export function nextHoldProgress(progress, holding, dt, fillPerSec = BLOW_FILL_PER_SEC) {
    if (!holding) return 0;
    const current = Math.max(0, Math.min(1, Number(progress) || 0));
    return Math.min(1, current + Math.max(0, Number(dt) || 0) * fillPerSec);
}

const BANNED = [
    "safe to drive",
    "fit to drive",
    "ok to drive",
    "okay to drive",
    "you can drive",
    "dürfen fahren",
    "fahren erlaubt",
    "nüchtern genug",
];

export function readingIsJoke(text) {
    const hay = String(text || "").toLowerCase();
    return !BANNED.some((phrase) => hay.includes(phrase));
}
