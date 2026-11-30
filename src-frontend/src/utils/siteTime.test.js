import {afterEach, describe, expect, it} from "vitest";
import {calendarKey, clockHHMM, daysBetweenKeys, setSiteTimeZone, wallStamp, zoneOffset} from "./siteTime";

afterEach(() => {
    setSiteTimeZone("UTC");
});

describe("site timezone wall clock", () => {
    it("shows a UTC instant in Europe/Zurich, not UK winter time", () => {
        setSiteTimeZone("Europe/Zurich");
        const instant = new Date("2026-02-09T20:10:00Z");
        expect(clockHHMM(instant)).toBe("21:10");
        expect(calendarKey(instant)).toBe("2026-02-09");
        expect(wallStamp(instant)).toBe("2026-02-09T21:10:00");
        expect(zoneOffset(instant)).toBe("+01:00");
    });

    it("keeps the next calendar day when Zurich is already tomorrow", () => {
        setSiteTimeZone("Europe/Zurich");
        const instant = new Date("2026-02-09T23:30:00Z");
        expect(calendarKey(instant)).toBe("2026-02-10");
        expect(clockHHMM(instant)).toBe("00:30");
        expect(daysBetweenKeys("2026-02-10", "2026-02-09")).toBe(1);
    });

    it("ignores an unexpanded compose placeholder", () => {
        expect(setSiteTimeZone("${TIME_ZONE:-Europe/London}")).not.toBe("${TIME_ZONE:-Europe/London}");
    });
});
