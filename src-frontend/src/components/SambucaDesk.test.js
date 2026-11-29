// @vitest-environment jsdom
import {afterEach, describe, expect, it, vi} from "vitest";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {ApresBoard, ChampReveal, SambucaCounter, SambucaSheet} from "./SambucaDesk";

afterEach(cleanup);

const skiweek = {
    resort: {name: "Zermatt"},
    today: {
        sambuca_mine: 4,
        logs: [
            {id: 1, kind: "sambuca", amount: 2, logged_at: "2026-02-09T21:10:00+01:00"},
            {id: 2, kind: "water", amount: 1, logged_at: "2026-02-09T21:12:00+01:00"},
        ],
    },
    board: {
        day: [
            {user_id: 1, username: "Lena", punkte: 40, elevation_m: 1800, sambuca: 4},
            {user_id: 2, username: "Mats", punkte: 22, elevation_m: 900, sambuca: 4},
        ],
        week: [
            {user_id: 2, username: "Mats", punkte: 80, elevation_m: 3200, sambuca: 9},
        ],
    },
    yesterday: {
        resort_day: "2026-02-08",
        count: 4,
        tied: true,
        users: [{user_id: 1, username: "Lena"}, {user_id: 2, username: "Mats"}],
    },
};

describe("Sambuca desk", () => {
    it("adds one sambuca on a single tap and ignores a double tap", async () => {
        const onAdd = vi.fn(() => Promise.resolve());
        const {act} = await import("@testing-library/react");
        render(<SambucaCounter count={3} pointsEach={5} onAdd={onAdd} onUndo={vi.fn()}/>);
        expect(screen.getByText("3")).toBeTruthy();
        expect(screen.getByText("5 pts")).toBeTruthy();
        const plus = screen.getByRole("button", {name: "Add one"});
        await act(async () => {
            plus.click();
            plus.click();
        });
        expect(onAdd).toHaveBeenCalledTimes(1);
        expect(onAdd).toHaveBeenCalledWith(1, false);
        expect(screen.getByText("4")).toBeTruthy();
        expect(screen.getByRole("status").textContent).toBe("Added");
    });

    it("undoes the last tap and asks for a second tap at the server limit", async () => {
        const onUndo = vi.fn(() => Promise.resolve());
        const onAdd = vi.fn()
            .mockRejectedValueOnce({status: 409, data: {code: "confirm_sambuca"}})
            .mockResolvedValueOnce(undefined);
        const {act} = await import("@testing-library/react");
        render(<SambucaCounter count={7} onAdd={onAdd} onUndo={onUndo}/>);
        const plus = screen.getByRole("button", {name: "Add one"});
        await act(async () => { plus.click(); });
        expect(screen.getByText("7")).toBeTruthy();
        expect(screen.getByRole("status").textContent).toMatch(/Tap \+1 again/);
        await act(async () => { plus.click(); });
        expect(onAdd).toHaveBeenLastCalledWith(1, true);
        expect(screen.getByText("8")).toBeTruthy();
        await act(async () => { screen.getByRole("button", {name: "Undo last"}).click(); });
        expect(onUndo).toHaveBeenCalledTimes(1);
        expect(screen.getByText("7")).toBeTruthy();
    });

    it("adds from the quick buttons and undoes the last entry", () => {
        const onAdd = vi.fn();
        const onUndo = vi.fn();
        render(<SambucaSheet skiweek={skiweek} onClose={vi.fn()} onAdd={onAdd} onUndo={onUndo}/>);
        expect(screen.getByText("4")).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: "+2"}));
        expect(onAdd).toHaveBeenCalledWith(2);
        fireEvent.click(screen.getByRole("button", {name: "Undo last"}));
        expect(onUndo).toHaveBeenCalled();
        expect(screen.getAllByText("+2").length).toBeGreaterThan(0);
        expect(screen.getByText("21:10")).toBeTruthy();
    });

    it("switches the Après board between Sambuca, piste and the week", () => {
        render(<ApresBoard skiweek={skiweek}/>);
        expect(screen.getByText("Lena")).toBeTruthy();
        fireEvent.click(screen.getByRole("tab", {name: "Piste"}));
        expect(screen.getByText("1800")).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: "Week"}));
        expect(screen.getByText("Mats")).toBeTruthy();
        expect(screen.queryByText("Lena")).toBeNull();
    });

    it("keeps the board when one après caption is not text", () => {
        render(<ApresBoard skiweek={{
            ...skiweek,
            cards: {
                huts: [
                    {id: 1, body: {bad: true}, image: null, fallback: true},
                    {id: 2, body: "The hut is warm.", image: null},
                ],
            },
        }}/>);
        expect(screen.getByText("The hut is warm.")).toBeTruthy();
        expect(screen.getByText("Lena")).toBeTruthy();
        expect(screen.getByText("The coach kept your photo.")).toBeTruthy();
        expect(screen.queryByText("[object Object]")).toBeNull();
    });

    it("does not start a second hut photo while the first is still saving", async () => {
        let release;
        const pending = new Promise((resolve) => { release = resolve; });
        const onUpload = vi.fn(() => pending);
        const {act} = await import("@testing-library/react");
        render(<ApresBoard skiweek={skiweek} onUpload={onUpload}/>);
        const hut = screen.getByLabelText("Hut magic");
        const file = new File(["jpeg"], "evening.jpg", {type: "image/jpeg"});
        await act(async () => {
            fireEvent.change(hut, {target: {files: [file]}});
        });
        await act(async () => {
            fireEvent.change(hut, {target: {files: [file]}});
        });
        expect(onUpload).toHaveBeenCalledTimes(1);
        expect(onUpload).toHaveBeenCalledWith("hut", [file]);
        expect(hut.accept).toContain(".heic");
        expect(hut.disabled).toBe(true);
        await act(async () => { release(); });
    });

    it("names every athlete who shares the crown", () => {
        render(<ChampReveal skiweek={skiweek} onClose={vi.fn()}/>);
        expect(screen.getByText(/Lena and Mats share the crown/)).toBeTruthy();
        expect(screen.queryByText(/drink/i)).toBeNull();
    });

    it("puts the day in the headline and keeps the count beside the names", () => {
        render(<ChampReveal lang="de" onClose={vi.fn()} skiweek={{
            ...skiweek,
            language: "de",
            starts_at: "2026-02-07T00:00:00+01:00",
        }}/>);
        expect(screen.getByRole("heading", {name: "Sambuca-Champ · Tag 2"})).toBeTruthy();
        expect(screen.getByText(/teilen sich die Krone · 4/)).toBeTruthy();
        expect(screen.queryByRole("button", {name: /Choose File/i})).toBeNull();
    });
});
