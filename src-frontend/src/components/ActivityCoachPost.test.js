// @vitest-environment jsdom
import React from "react";
import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {Provider} from "react-redux";
import {ActivityCoachPost, activityPictures, displayedActivityPicture} from "./competitionChrome";
import store from "../utils/store";

vi.mock("../utils/protectedMedia", () => ({
    useProtectedImage: (url) => ({src: url || null, failed: !url}),
}));

function stubMatchMedia() {
    window.matchMedia = (query) => ({
        matches: false,
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
        addListener: () => {},
        removeListener: () => {},
        dispatchEvent: () => false,
    });
}

const posted = "2026-10-25T08:00:00Z";

function activityMessage() {
    return {
        id: 9,
        kind: "activity",
        body: "That run looked honest. The hill did not clap.",
        athlete_name: "Charlotte",
        workout_user_id: 4,
        workout_summary: "52 min Run",
        points_capped: 18,
        points_raw: 18,
        posted_at: posted,
        replies: [
            {
                id: 21,
                kind: "photo",
                is_coach: false,
                image: "/api/drill-instructor/message/21/picture/",
                body: "The hill, before the coach got to it.",
                posted_at: posted,
                author_name: "Charlotte",
            },
            {
                id: 22,
                kind: "reaction",
                is_coach: true,
                image: "/api/drill-instructor/message/22/picture/",
                body: "Posted it. The coach redrew the hill steeper.",
                posted_at: posted,
            },
        ],
        reacts: [],
    };
}

function renderPost(message = activityMessage(), canReply = false) {
    return render(
        <Provider store={store}>
            <ActivityCoachPost
                message={message}
                persona={{name: "Drill Sergeant", avatar: "sergeant", theme_color: "#d7ff3e"}}
                meId={4}
                canReply={canReply}
                competitionId={3}
            />
        </Provider>,
    );
}

describe("activity coach post", () => {
    beforeEach(() => {
        stubMatchMedia();
    });

    afterEach(() => {
        cleanup();
    });

    it("shows the coach edit instead of the original upload", () => {
        renderPost();
        expect(screen.getByText("That run looked honest. The hill did not clap.")).toBeTruthy();
        expect(screen.queryByRole("img", {name: "Upload from Charlotte"})).toBeNull();
        expect(screen.getByRole("img", {name: "Coach edit of Charlotte's Run"})).toBeTruthy();
        expect(screen.getByText("Posted it. The coach redrew the hill steeper.")).toBeTruthy();
        expect(displayedActivityPicture(activityMessage())).toMatchObject({
            url: "/api/drill-instructor/message/22/picture/",
            kind: "edit",
        });
        expect(activityPictures(activityMessage()).upload).toContain("/21/picture/");
    });

    it("falls back to the original until a coach edit exists", () => {
        const message = activityMessage();
        message.replies = message.replies.filter((reply) => reply.kind !== "reaction");
        renderPost(message);
        expect(screen.getByRole("img", {name: "Photo from Charlotte"})).toBeTruthy();
        expect(screen.queryByRole("img", {name: /Coach edit/})).toBeNull();
        expect(displayedActivityPicture(message).kind).toBe("upload");
    });

    it("opens the activity detail with the same coach reaction", () => {
        renderPost();
        fireEvent.click(screen.getByRole("button", {name: "Activity detail for Charlotte's Run"}));
        expect(screen.getByRole("dialog", {name: "Charlotte · Run"})).toBeTruthy();
        expect(screen.getAllByText("That run looked honest. The hill did not clap.").length).toBeGreaterThan(1);
    });

    it("does not offer Roast me or Plan tomorrow above the reply box", () => {
        renderPost(activityMessage(), true);
        fireEvent.click(screen.getByRole("button", {name: /repl/i}));
        expect(screen.queryByRole("button", {name: "Roast me"})).toBeNull();
        expect(screen.queryByRole("button", {name: "Plan tomorrow"})).toBeNull();
        expect(screen.getByRole("textbox", {name: "Reply to Drill Sergeant"})).toBeTruthy();
        expect(screen.getByText("That run looked honest. The hill did not clap.")).toBeTruthy();
        expect(screen.getByRole("img", {name: "Coach edit of Charlotte's Run"})).toBeTruthy();
    });

    it("still shows the activity when the coach line is missing", () => {
        renderPost({...activityMessage(), body: null, replies: []});
        expect(screen.getByText("Charlotte")).toBeTruthy();
    });

    it("still shows the activity when a coach reply has no text", () => {
        render(
            <Provider store={store}>
                <ActivityCoachPost
                    message={{
                        ...activityMessage(),
                        replies: [{
                            id: 30,
                            kind: "reaction",
                            is_coach: true,
                            body: null,
                            posted_at: posted,
                        }],
                    }}
                    persona={{name: "Drill Sergeant", avatar: "sergeant", theme_color: "#d7ff3e"}}
                    meId={4}
                    canReply
                    defaultOpen
                    competitionId={3}
                />
            </Provider>,
        );
        expect(screen.getByText("Charlotte")).toBeTruthy();
        expect(screen.getByLabelText("Reply to Drill Sergeant")).toBeTruthy();
    });

    it("still shows a coach reaction when the activity has no photo", () => {
        const message = activityMessage();
        message.replies = [];
        renderPost(message);
        expect(screen.getByText("That run looked honest. The hill did not clap.")).toBeTruthy();
        expect(screen.queryByRole("img", {name: /Coach edit/i})).toBeNull();
    });

    it("opens the shareable workout recap card modal from a feed post", () => {
        renderPost();
        fireEvent.click(screen.getByRole("button", {name: "Share Charlotte's Run recap"}));
        expect(screen.getByRole("dialog", {name: "Share recap card"})).toBeTruthy();
        expect(screen.getByTestId("share-recap-preview")).toBeTruthy();
        expect(screen.getByRole("button", {name: /Download PNG/i})).toBeTruthy();
    });
});
