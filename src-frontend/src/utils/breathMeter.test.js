import {describe, expect, it} from "vitest";
import {skiT} from "./skiI18n";
import {
    meterIsOpen,
    meterReading,
    nextHoldProgress,
    nextMicProgress,
    readingIsJoke,
    verdictKey,
    verdictKeys,
} from "./breathMeter";

const EVENING = new Date("2026-02-09T18:30:00+01:00");
const LATE = new Date("2026-02-10T03:30:00+01:00");
const CLOSED_AFTERNOON = new Date("2026-02-09T16:00:00+01:00");
const CLOSED_MORNING = new Date("2026-02-10T04:00:00+01:00");

describe("après meter window", () => {
    it("is open from 17:00 until 04:00 resort time", () => {
        expect(meterIsOpen(EVENING, "Europe/Zurich")).toBe(true);
        expect(meterIsOpen(new Date("2026-02-09T17:00:00+01:00"), "Europe/Zurich")).toBe(true);
        expect(meterIsOpen(LATE, "Europe/Zurich")).toBe(true);
        expect(meterIsOpen(CLOSED_AFTERNOON, "Europe/Zurich")).toBe(false);
        expect(meterIsOpen(CLOSED_MORNING, "Europe/Zurich")).toBe(false);
    });
});

describe("après meter reading", () => {
    it("grows with the sambuca count and stays a joke", () => {
        const sober = meterReading(0, 7);
        const merry = meterReading(4, 7);
        expect(merry).toBeGreaterThan(sober);
        expect(sober).toBeGreaterThanOrEqual(0.05);
        expect(merry).toBeLessThanOrEqual(3.2);
        for (const key of verdictKeys()) {
            for (const lang of ["en", "de"]) {
                const line = skiT(lang, {
                    trace: "meterTrace",
                    hut: "meterHut",
                    apres: "meterApres",
                    crown: "meterCrown",
                    legend: "meterLegend",
                }[key]);
                expect(readingIsJoke(line)).toBe(true);
                expect(readingIsJoke(skiT(lang, "meterDisclaimer"))).toBe(true);
            }
        }
        expect(verdictKey(0.1)).toBe("trace");
        expect(verdictKey(2.4)).toBe("legend");
    });

    it("fills while blowing and drops when the noise stops", () => {
        expect(nextMicProgress(0, 0.2, 0.5)).toBeGreaterThan(0.2);
        expect(nextMicProgress(0.5, 0.01, 0.5)).toBeLessThan(0.5);
        expect(nextHoldProgress(0.4, true, 0.5)).toBeGreaterThan(0.4);
        expect(nextHoldProgress(0.4, false, 0.5)).toBe(0);
    });
});
