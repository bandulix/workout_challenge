// @vitest-environment jsdom
import React from "react";
import {cleanup, render, screen} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";
import {Provider} from "react-redux";
import {AnnouncementPost} from "./competitionChrome";
import store from "../utils/store";

vi.mock("../utils/protectedMedia", () => ({
    useProtectedImage: (url) => ({src: url ? `blob:${url}` : null, failed: !url}),
}));

const persona = {name: "Alpine Coach", avatar: "megaphone", theme_color: "#d7ff3e"};

function skiPost(overrides = {}) {
    return {
        id: 41,
        kind: "skiweek",
        body: "The hut at Zermatt is warm. The mountain stays cold.",
        posted_at: "2026-02-09T21:10:00Z",
        image: "/api/drill-instructor/message/41/picture/",
        replies: [],
        reacts: [],
        ...overrides,
    };
}

function renderPost(message) {
    return render(
        <Provider store={store}>
            <AnnouncementPost message={message} persona={persona} canReply={false}/>
        </Provider>,
    );
}

describe("ski week feed post", () => {
    afterEach(cleanup);

    it("shows the après postcard and its coach line", () => {
        renderPost(skiPost());
        expect(screen.getByText("Ski week")).toBeTruthy();
        expect(screen.getByText(/hut at Zermatt/)).toBeTruthy();
        expect(screen.getByRole("button", {name: "View Ski week"})).toBeTruthy();
    });

    it("stays on screen when the coach line or the picture is missing", () => {
        const {rerender} = renderPost(skiPost({body: null, image: null}));
        expect(screen.getByText("Ski week")).toBeTruthy();
        expect(screen.queryByRole("button", {name: "View Ski week"})).toBeNull();
        rerender(
            <Provider store={store}>
                <AnnouncementPost message={skiPost({body: {bad: true}, image: null})} persona={persona} canReply={false}/>
            </Provider>,
        );
        expect(screen.getByText("Ski week")).toBeTruthy();
        expect(screen.queryByText("[object Object]")).toBeNull();
    });
});
