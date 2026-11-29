import {describe, expect, it} from "vitest";
import {displayCoachText, stripCharacterCountSuffix} from "./coachText";

describe("stripCharacterCountSuffix", () => {
    it.each([
        ["Great work (214 Zeichen)", "Great work"],
        ["Great work (214 Zeichen).", "Great work."],
        ["Great work (220 characters)", "Great work"],
        ["Great work (220 chars)", "Great work"],
        ["Great work (220 CHARACTERS)", "Great work"],
        ["Great work (220 characters) and then more", "Great work (220 characters) and then more"],
        ["214 km of jokes", "214 km of jokes"],
    ])("filters only a trailing count from %j", (value, expected) => {
        expect(stripCharacterCountSuffix(value)).toBe(expected);
    });
});

describe("displayCoachText", () => {
    it("turns a missing coach line into an empty string", () => {
        expect(displayCoachText(null)).toBe("");
        expect(displayCoachText(undefined)).toBe("");
        expect(displayCoachText(12)).toBe("");
        expect(displayCoachText("The hut is warm.\u200b")).toBe("The hut is warm.");
    });
});
