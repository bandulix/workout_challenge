// @vitest-environment jsdom
import React from "react";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";
import {SquadBoostContent, formatBoostTimeLeft} from "./SquadBoostCard";

afterEach(cleanup);

describe("SquadBoostCard", () => {
    it("formats countdown hours and minutes cleanly", () => {
        expect(formatBoostTimeLeft(41 * 3600 + 12 * 60)).toBe("41h 12m left");
        expect(formatBoostTimeLeft(45 * 60)).toBe("45m left");
        expect(formatBoostTimeLeft(0)).toBe("Ended");
    });

    it("offers a 1-tap launch CTA when no boost is active", () => {
        const onLaunch = vi.fn();
        render(
            <SquadBoostContent
                data={{
                    active: null,
                    can_launch: true,
                    defaults: {target_members: 3, min_minutes: 20, reward_points: 15, reward_shield: true},
                }}
                onLaunch={onLaunch}
            />,
        );

        expect(screen.getByText(/Rally 3 crew to log any 20\+ min session/i)).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: /Start 48h Boost/i}));
        expect(onLaunch).toHaveBeenCalledOnce();
    });

    it("shows live progress, crew slots, and 1-tap Log CTA when active", () => {
        const onLog = vi.fn();
        render(
            <SquadBoostContent
                data={{
                    active: {
                        id: 4,
                        title: "48h Squad Boost",
                        target_members: 3,
                        min_minutes: 20,
                        completed_count: 1,
                        remaining_members: 2,
                        progress_percent: 33,
                        seconds_remaining: 36 * 3600,
                        reward_points: 15,
                        reward_shield: true,
                        unlocked: false,
                        user_completed: false,
                        completed_members: [
                            {id: 2, first_name: "Sam", is_you: false, minutes: 32},
                        ],
                    },
                    can_launch: false,
                }}
                onLogSession={onLog}
            />,
        );

        expect(screen.getByText(/1 of 3 crew logged a 20\+ min session/i)).toBeTruthy();
        expect(screen.getByText("Sam")).toBeTruthy();
        expect(screen.getByText("+15P")).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: /Log 20\+ min/i}));
        expect(onLog).toHaveBeenCalledOnce();
    });

    it("renders unlocked celebration state without log CTA", () => {
        render(
            <SquadBoostContent
                data={{
                    active: {
                        id: 5,
                        title: "48h Squad Boost",
                        target_members: 2,
                        min_minutes: 20,
                        completed_count: 2,
                        remaining_members: 0,
                        progress_percent: 100,
                        seconds_remaining: 1000,
                        reward_points: 15,
                        reward_shield: true,
                        unlocked: true,
                        user_completed: true,
                        completed_members: [
                            {id: 1, first_name: "Alex", is_you: true, minutes: 25},
                            {id: 2, first_name: "Sam", is_you: false, minutes: 22},
                        ],
                    },
                    can_launch: false,
                }}
            />,
        );

        expect(screen.getByText(/Crew boost unlocked/i)).toBeTruthy();
        expect(screen.queryByRole("button", {name: /Log 20\+ min/i})).toBeNull();
    });
});
