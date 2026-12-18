// @vitest-environment jsdom
import React from "react";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";
import ShareMomentModal from "./ShareMomentModal";
import {buildWorkoutShareData, firstRoastLine} from "../utils/shareCard";

vi.mock("../utils/protectedMedia", () => ({
    useProtectedImage: (url) => ({src: url || null, failed: !url}),
}));

afterEach(cleanup);

describe("ShareMomentModal & shareCard helpers", () => {
    it("truncates long coach roasts cleanly to a punchy first line", () => {
        const long = "That run looked honest. The hill did not clap, and neither did your calves after kilometer four when you started negotiating with gravity.";
        expect(firstRoastLine(long, 60)).toBe("That run looked honest.");
        expect(firstRoastLine("Short roast.")).toBe("Short roast.");
    });

    it("builds workout recap share data safely", () => {
        const data = buildWorkoutShareData({
            title: "Run",
            athleteName: "Charlotte",
            competitionName: "Autumn Push",
            stats: [
                {label: "Distance", value: "8.2", unit: "km"},
                {label: "Time", value: "44", unit: "min"},
                {label: "Points", value: "28", unit: "pts"},
            ],
            roast: "Solid miles. Now hydrate.",
            personaName: "Drill Sergeant",
            imageUrl: "/api/photo/1/",
        });

        expect(data.title).toBe("Run");
        expect(data.roastLine).toBe("Solid miles. Now hydrate.");
        expect(data.stats).toHaveLength(3);
    });

    it("renders a dark+volt recap preview with optional photo toggle and share/download controls", () => {
        render(
            <ShareMomentModal
                title="Run"
                athleteName="Charlotte"
                competitionName="Autumn Push"
                stats={[
                    {label: "Distance", value: "8.2", unit: "km"},
                    {label: "Time", value: "44", unit: "min"},
                    {label: "Points", value: "28", unit: "pts"},
                ]}
                roast="That run looked honest. The hill did not clap."
                personaName="Drill Sergeant"
                imageUrl="/api/photo/1/"
                onClose={vi.fn()}
            />,
        );

        expect(screen.getByTestId("share-recap-preview")).toBeTruthy();
        expect(screen.getByText("Charlotte")).toBeTruthy();
        expect(screen.getByText("Run")).toBeTruthy();
        expect(screen.getByText(/That run looked honest/i)).toBeTruthy();
        expect(screen.getByRole("img", {name: "Charlotte's Run"})).toBeTruthy();

        const toggle = screen.getByRole("button", {name: /Photo included/i});
        fireEvent.click(toggle);
        expect(screen.queryByRole("img", {name: "Charlotte's Run"})).toBeNull();

        expect(screen.getByRole("button", {name: /^Share$/i})).toBeTruthy();
        expect(screen.getByRole("button", {name: /Download PNG/i})).toBeTruthy();
    });
});
