// @vitest-environment jsdom
import {afterEach, describe, expect, it, vi} from "vitest";
import {cleanup, render, screen} from "@testing-library/react";
import SkiWeekHome from "./SkiWeekHome";

afterEach(cleanup);

vi.mock("./PersonaAvatar", () => ({default: () => <span data-testid="coach-avatar"/>}));
vi.mock("./ProfileAvatar", () => ({default: () => <span data-testid="crew-avatar"/>}));
vi.mock("../utils/toasts", () => ({toast: {success: vi.fn(), error: vi.fn()}}));

const BEFORE = new Date("2026-02-06T12:00:00+01:00");
const AT = new Date("2026-02-08T00:00:00+01:00");

function skiweek() {
    return {
        enabled: true,
        phase: "prestart",
        starts_at: "2026-02-08T00:00:00+01:00",
        resort: {name: "Zermatt"},
        weather: {
            available: true,
            is_snowing: true,
            mood: "snowing",
            fresh_snow_cm: 12,
            snowfall_24h_cm: 12,
            snowfall_72h_cm: 28,
            attribution: "Weather and snow: Open-Meteo.com",
            current: {
                weather_code: 71,
                temperature_c: -4,
                snow_valley_cm: 80,
                snow_summit_cm: 160,
                freezing_level_m: 1480,
            },
            opening_days: [
                {date: "2026-02-08", weather_code: 71, snowfall_cm: 6},
            ],
            opening_forecast_ready: true,
        },
        coach_teaser: {
            body: "Zermatt has 12 cm of fresh snow. The mountain is waiting.",
            persona: {name: "Alpine Coach", avatar: "zen"},
            posted: true,
        },
    };
}

describe("SkiWeekHome countdown", () => {
    it("shows the ticking clock, snow report, coach, and crew before the start", () => {
        render(
            <SkiWeekHome
                skiweek={skiweek()}
                participants={[{id: 1, username: "Lena"}, {id: 2, username: "Mats"}]}
                now={BEFORE}
            />,
        );
        expect(screen.getByRole("timer").textContent).toContain("1");
        expect(screen.getByText("Zermatt")).toBeTruthy();
        expect(screen.getByText("12 cm fresh snow")).toBeTruthy();
        expect(screen.getByText("Day")).toBeTruthy();
        expect(screen.getByText("80")).toBeTruthy();
        expect(screen.getByText("160")).toBeTruthy();
        expect(screen.getByText(/freezing level 1480 m/)).toBeTruthy();
        expect(screen.getByText("Alpine Coach")).toBeTruthy();
        expect(screen.getByTestId("coach-avatar")).toBeTruthy();
        expect(screen.getAllByText(/fresh snow/).length).toBeGreaterThan(0);
        expect(screen.getByText("Lena")).toBeTruthy();
        expect(screen.getByRole("button", {name: /Share/})).toBeTruthy();
        expect(screen.getByText("Weather and snow: Open-Meteo.com")).toBeTruthy();
    });

    it("opens the piste when the countdown reaches zero", () => {
        const {rerender} = render(<SkiWeekHome skiweek={skiweek()} now={BEFORE}/>);
        expect(screen.getByRole("timer")).toBeTruthy();
        rerender(<SkiWeekHome skiweek={skiweek()} now={AT}/>);
        expect(screen.getByText("Piste open")).toBeTruthy();
        expect(screen.queryByRole("timer")).toBeNull();
        expect(screen.queryByLabelText("Snow report")).toBeNull();
        expect(screen.queryByText("12 cm fresh snow")).toBeNull();
        expect(screen.queryByText(/fresh snow/)).toBeNull();
    });

    it("shows today's points even when vertical is still zero", () => {
        const live = skiweek();
        live.phase = "live";
        live.today = {piste: {elevation_m: 0, runs: 0, distance_km: 0}, my_points: 50};
        render(<SkiWeekHome skiweek={live} variant="live" now={AT}/>);
        expect(screen.getByText("Points")).toBeTruthy();
        expect(screen.getByText("50")).toBeTruthy();
        expect(screen.getByText("Vertical")).toBeTruthy();
        expect(screen.getAllByText("0").length).toBeGreaterThan(0);
        expect(screen.queryByText(/Yesterday/)).toBeNull();
        expect(screen.queryByLabelText("Snow report")).toBeNull();
        expect(screen.queryByText("12 cm fresh snow")).toBeNull();
        expect(screen.queryByText("80")).toBeNull();
    });

    it("shows yesterday's piste under today's numbers and hides an empty day", () => {
        const live = skiweek();
        live.phase = "live";
        live.today = {
            piste: {elevation_m: 800, runs: 4, distance_km: 12},
            my_points: 20,
            yesterday_piste: {elevation_m: 2340, runs: 12, distance_km: 38},
        };
        const {rerender} = render(<SkiWeekHome skiweek={live} variant="live" now={AT}/>);
        expect(screen.getByText("Yesterday: 2,340 m · 12 runs · 38 km downhill")).toBeTruthy();
        live.today = {...live.today, yesterday_piste: null};
        rerender(<SkiWeekHome skiweek={{...live, today: {...live.today}}} variant="live" now={AT}/>);
        expect(screen.queryByText(/Yesterday/)).toBeNull();
    });

    it("repeats a short teaser on the feed", () => {
        render(<SkiWeekHome skiweek={skiweek()} variant="teaser" now={BEFORE}/>);
        expect(screen.getByText(/1d /)).toBeTruthy();
        expect(screen.getByText("Alpine Coach")).toBeTruthy();
        expect(screen.getByTestId("coach-avatar")).toBeTruthy();
    });
});
