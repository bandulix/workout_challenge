// @vitest-environment jsdom
import {afterEach, describe, expect, it, vi} from "vitest";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {ApresBoard, ChampReveal, SambucaCounter, SambucaSheet} from "./SambucaDesk";

afterEach(cleanup);

const skiweek = {
    resort: {name: "Zermatt"},
    timezone: "Europe/Zurich",
    today: {
        sambuca_mine: 4,
        logs: [
            {id: 1, kind: "sambuca", amount: 2, logged_at: "2026-02-09T21:10:00+01:00"},
            {id: 2, kind: "water", amount: 1, logged_at: "2026-02-09T21:12:00+01:00"},
        ],
    },
    board: {
        day: [
            {user_id: 1, username: "Lena", punkte: 40, piste_points: 18, elevation_m: 1800, sambuca: 4},
            {user_id: 2, username: "Mats", punkte: 22, piste_points: 2, elevation_m: 900, sambuca: 4},
        ],
        week: [
            {user_id: 2, username: "Mats", punkte: 80, piste_points: 35, elevation_m: 3200, sambuca: 9},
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

    it("prints a sip in the resort zone instead of the UTC digits", () => {
        render(<SambucaSheet skiweek={{
            ...skiweek,
            timezone: "Europe/Zurich",
            today: {
                sambuca_mine: 1,
                logs: [{id: 1, kind: "sambuca", amount: 1, logged_at: "2026-02-09T20:10:00Z"}],
            },
        }} onClose={vi.fn()} onAdd={vi.fn()} onUndo={vi.fn()}/>);
        expect(screen.getByText("21:10")).toBeTruthy();
        expect(screen.queryByText("20:10")).toBeNull();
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
        expect(screen.getByText("18")).toBeTruthy();
        expect(screen.queryByText("1800")).toBeNull();
        fireEvent.click(screen.getByRole("button", {name: "Week"}));
        expect(screen.getByText("Mats")).toBeTruthy();
        expect(screen.queryByText("Lena")).toBeNull();
    });

    it("shows a ski activity's points on the Piste tab when vertical is missing", () => {
        render(<ApresBoard skiweek={{
            ...skiweek,
            board: {
                day: [{
                    user_id: 1, username: "Lena", punkte: 55, piste_points: 55,
                    elevation_m: 0, sambuca: 0, sambuca_points: 0,
                }],
                week: [],
            },
        }}/>);
        fireEvent.click(screen.getByRole("tab", {name: "Piste"}));
        expect(screen.getByText("55")).toBeTruthy();
        expect(screen.queryByText("0")).toBeNull();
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
        expect(screen.getByText(/The coach kept your photo/)).toBeTruthy();
        expect(screen.queryByText("[object Object]")).toBeNull();
    });

    it("says who sees a hut photo and a split, and shows an upload error", async () => {
        const onUpload = vi.fn(() => Promise.reject(new Error("That photo is too large. Choose a smaller one and try again.")));
        const {act} = await import("@testing-library/react");
        render(<ApresBoard skiweek={skiweek} onUpload={onUpload}/>);
        expect(screen.getByText(/posts it to the group feed/)).toBeTruthy();
        expect(screen.getByText(/only you can see it/i)).toBeTruthy();
        expect(screen.getByText(/not posted to the group/i)).toBeTruthy();
        expect(screen.getByText(/during the day/i)).toBeTruthy();
        expect(screen.getByText(/at Après in the evening/i)).toBeTruthy();
        const hut = screen.getByLabelText("Hut magic");
        const file = new File(["jpeg"], "evening.jpg", {type: "image/jpeg"});
        await act(async () => {
            fireEvent.change(hut, {target: {files: [file]}});
        });
        expect(await screen.findByRole("alert")).toBeTruthy();
        expect(screen.getByRole("alert").textContent).toMatch(/too large/);
    });

    it("lets you pick a story or a feed size before anything is posted", () => {
        render(<ApresBoard skiweek={{
            ...skiweek,
            cards: {memories: [{
                id: 9, kind: "hut", download: "/api/competition/1/skiweek/cards/9/image/",
                place: "Zermatt", challenge: "Skiwoche E2E", resort_day: "2026-11-29",
                body: "The hut at Zermatt is warm.", edit: "ready",
            }]},
        }}/>);
        fireEvent.click(screen.getByRole("button", {name: "Share"}));
        expect(screen.getByText(/Nothing is posted until you confirm/)).toBeTruthy();
        expect(screen.getByRole("button", {name: /1080×1920/})).toBeTruthy();
        expect(screen.getByRole("button", {name: /1080×1350/})).toBeTruthy();
    });

    it("waits for the evening photo before sending the split", async () => {
        const onUpload = vi.fn(() => Promise.resolve());
        const {act} = await import("@testing-library/react");
        render(<ApresBoard skiweek={skiweek} onUpload={onUpload}/>);
        const slope = screen.getByLabelText("Slope photo");
        const file = new File(["jpeg"], "slope.jpg", {type: "image/jpeg"});
        await act(async () => {
            fireEvent.change(slope, {target: {files: [file]}});
        });
        expect(onUpload).not.toHaveBeenCalled();
        expect(screen.getByRole("status").textContent).toMatch(/1 of 2/);
        expect(screen.getByLabelText("Preview of your before/after card")).toBeTruthy();
    });

    it("shows the German explanation and the AI wait on a pending postcard", () => {
        render(<ApresBoard lang="de" skiweek={{
            ...skiweek,
            cards: {huts: [{id: 3, kind: "hut", edit: "pending", fallback: true, body: "Die Hütte ist warm."}]},
        }}/>);
        expect(screen.getByText(/Feed der Gruppe/)).toBeTruthy();
        expect(screen.getByText(/Original bleibt erhalten/)).toBeTruthy();
        expect(screen.getByRole("status").textContent).toMatch(/Postkarte/);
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
        expect(onUpload).toHaveBeenCalledWith("hut", [file], expect.any(Function));
        expect(hut.accept).toContain(".heic");
        expect(hut.disabled).toBe(true);
        await act(async () => { release(); });
    });

    it("raises a card on someone else's sambuca and strikes an upheld one", async () => {
        const onRaise = vi.fn(() => Promise.resolve());
        const onAck = vi.fn(() => Promise.resolve());
        const {act} = await import("@testing-library/react");
        const board = {
            ...skiweek,
            today: {
                ...skiweek.today,
                sips: [
                    {id: 9, user_id: 2, name: "Mats", amount: 1, card: null, discounted: false},
                    {id: 8, user_id: 1, name: "Lena", amount: 1, card: null, discounted: false},
                    {
                        id: 7, user_id: 3, name: "Noor", amount: 2, discounted: false,
                        card: {id: 4, status: "open", reason: "The glass looked full.", acks: 1, needed: 2, voted: false},
                    },
                    {
                        id: 6, user_id: 4, name: "Otto", amount: 1, discounted: true,
                        card: {id: 5, status: "upheld", reason: "", acks: 2, needed: 2, voted: true},
                    },
                ],
            },
        };
        render(<ApresBoard skiweek={board} viewerId={1} onRaiseCard={onRaise} onAckCard={onAck}/>);
        expect(screen.queryByRole("button", {name: "Yellow card"})).toBeTruthy();
        fireEvent.click(screen.getByRole("button", {name: "Yellow card"}));
        fireEvent.change(screen.getByLabelText("Optional reason"), {target: {value: "Didn't see it"}});
        await act(async () => {
            fireEvent.click(screen.getByRole("button", {name: "Raise card"}));
        });
        expect(onRaise).toHaveBeenCalledWith(9, "Didn't see it");
        await act(async () => {
            fireEvent.click(screen.getByRole("button", {name: "Acknowledge"}));
        });
        expect(onAck).toHaveBeenCalledWith(4);
        const struck = screen.getByText("Otto · +1");
        expect(struck.className).toContain("ski-sip-who");
        expect(struck.closest("li").className).toContain("is-out");
        expect(screen.getAllByText("Yellow card").length).toBeGreaterThan(0);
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
