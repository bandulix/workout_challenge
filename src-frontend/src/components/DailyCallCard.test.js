// @vitest-environment jsdom
import React from "react";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {MemoryRouter} from "react-router-dom";
import DailyCallCard, {buildDailyCall} from "./DailyCallCard";

describe("DailyCallCard", () => {
    const storage = new Map();

    beforeEach(() => {
        storage.clear();
        Object.defineProperty(window, "localStorage", {
            configurable: true,
            value: {
                getItem: (key) => (storage.has(key) ? storage.get(key) : null),
                setItem: (key, val) => storage.set(key, String(val)),
                removeItem: (key) => storage.delete(key),
            },
        });
    });

    afterEach(cleanup);

    it("fuses readiness, rival gap, and expedition pace into one concrete call", () => {
        const call = buildDailyCall({
            readiness: {band: "green"},
            rivalModel: {
                kind: "chasing",
                challengeId: 5,
                challengeName: "Autumn Push",
                rivalUsername: "alex",
                rivalPlacesAhead: 1,
                pointsGap: 18,
            },
            expedition: {
                enabled: true,
                progress_percent: 40,
                pace_percent: 50,
                route_title: "Summit Trail",
            },
        });

        expect(call.pillLabel).toBe("Primed");
        expect(call.headline).toMatch(/30-min steady push toward @alex/i);
        expect(call.chips.map((c) => c.label)).toEqual([
            "18P to @alex",
            "Trail 40% · 10% behind pace",
        ]);
    });

    it("prioritizes a live Squad Boost when the user hasn't contributed yet", () => {
        const call = buildDailyCall({
            readiness: {band: "green"},
            squadBoost: {
                unlocked: false,
                user_completed: false,
                min_minutes: 20,
                completed_count: 1,
                target_members: 3,
                remaining_members: 2,
            },
        });

        expect(call.headline).toMatch(/20\+ min session to power the Squad Boost/i);
        expect(call.chips.some((c) => c.label.includes("Squad Boost: 1/3"))).toBe(true);
    });

    it("switches cleanly to a positive rest-day state and supports undo", () => {
        const onLog = vi.fn();
        render(
            <MemoryRouter>
                <DailyCallCard
                    userId={7}
                    readiness={{band: "red", why: "High load over the last 6 days."}}
                    onLogSession={onLog}
                />
            </MemoryRouter>,
        );

        expect(screen.getByText(/Day to rest and recover/i)).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: /Take Rest Day/i}));
        expect(screen.getByText(/Rest day locked in/i)).toBeTruthy();

        fireEvent.click(screen.getByRole("button", {name: /Undo rest day/i}));
        expect(screen.getByText(/Day to rest and recover/i)).toBeTruthy();

        fireEvent.click(screen.getByRole("button", {name: /Log Session/i}));
        expect(onLog).toHaveBeenCalledOnce();
    });
});
