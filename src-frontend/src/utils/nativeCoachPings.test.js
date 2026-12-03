import {describe, expect, it} from "vitest";
import {isEligibleCoachKind} from "./nativeCoachPings";

describe("native coach notification eligibility", () => {
    it("does not notify participants about public inactivity or last-place penalties", () => {
        expect(isEligibleCoachKind("dunce")).toBe(false);
        expect(isEligibleCoachKind("sigh")).toBe(false);
        expect(isEligibleCoachKind("duel")).toBe(false);
    });

    it("keeps activity comments and the crown post, and skips echo updates", () => {
        expect(isEligibleCoachKind("activity")).toBe(true);
        expect(isEligibleCoachKind("skiweek")).toBe(true);
        expect(isEligibleCoachKind("echo")).toBe(false);
        expect(isEligibleCoachKind("claim")).toBe(false);
        expect(isEligibleCoachKind("war")).toBe(false);
    });
});
