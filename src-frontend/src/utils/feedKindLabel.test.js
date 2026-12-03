import {describe, expect, it} from "vitest";
import {feedKindLabel} from "./feedKindLabel";

describe("feedKindLabel", () => {
    it("does not advertise removed orders or duels", () => {
        expect(feedKindLabel("order")).toBe("Note");
        expect(feedKindLabel("duel")).toBe("Note");
        expect(feedKindLabel("skiweek")).toBe("Ski week");
        expect(feedKindLabel("meter")).toBe("Après meter");
    });
});
