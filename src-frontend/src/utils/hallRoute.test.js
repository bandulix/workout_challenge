import {describe, expect, it} from "vitest";
import {COACH_HALL} from "./hallRoute";

describe("COACH_HALL", () => {
    it("sends the old hall route to the coach page section", () => {
        expect(COACH_HALL).toBe("/coach#hall-of-roasts");
        expect(COACH_HALL.startsWith("/hall")).toBe(false);
    });
});
