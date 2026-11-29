// @vitest-environment jsdom
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {BreathMeterButton, BreathMeterSheet} from "./BreathMeter";

beforeEach(() => {
    vi.stubGlobal("requestAnimationFrame", () => 1);
    vi.stubGlobal("cancelAnimationFrame", () => {});
});
afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
});

describe("Après meter", () => {
    it("hides outside the evening window", () => {
        const afternoon = new Date("2026-02-09T15:00:00+01:00");
        const {rerender} = render(
            <BreathMeterButton now={afternoon} timeZone="Europe/Zurich" count={1}/>,
        );
        expect(screen.queryByRole("button", {name: "Après meter"})).toBeNull();
        rerender(
            <BreathMeterButton now={new Date("2026-02-09T19:00:00+01:00")} timeZone="Europe/Zurich" count={2}/>,
        );
        expect(screen.getByRole("button", {name: "Après meter"})).toBeTruthy();
    });

    it("falls back to hold-to-blow when the microphone is refused", async () => {
        const {act} = await import("@testing-library/react");
        render(
            <BreathMeterSheet
                count={1}
                onClose={vi.fn()}
                listen={() => Promise.reject(new Error("denied"))}
            />,
        );
        await act(async () => {});
        expect(screen.getByRole("button", {name: "Hold to blow"})).toBeTruthy();
        expect(screen.getByText(/Nothing is recorded|Hold the button/)).toBeTruthy();
        expect(screen.getByText(/Never drive after drinking/)).toBeTruthy();
    });

    it("shows a joke result and can share it", async () => {
        const onShare = vi.fn(() => Promise.resolve());
        const {act} = await import("@testing-library/react");
        render(<BreathMeterSheet preview="result" count={3} onClose={vi.fn()} onShare={onShare}/>);
        expect(screen.getByText(/‰/)).toBeTruthy();
        expect(screen.getByText(/Never drive after drinking/)).toBeTruthy();
        expect(screen.queryByText(/safe to drive/i)).toBeNull();
        await act(async () => {
            fireEvent.click(screen.getByRole("button", {name: "Share to the feed"}));
        });
        expect(onShare).toHaveBeenCalledTimes(1);
        const payload = onShare.mock.calls[0][0];
        expect(payload.reading).toBeGreaterThan(0);
        expect(["trace", "hut", "apres", "crown", "legend"]).toContain(payload.verdict);
    });
});
