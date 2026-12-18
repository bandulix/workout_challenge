// @vitest-environment jsdom
import React from "react";
import {cleanup, render} from "@testing-library/react";
import {afterEach, describe, expect, it} from "vitest";
import {MemoryRouter} from "react-router-dom";
import AppBackdrop from "./AppBackdrop";

afterEach(cleanup);

describe("AppBackdrop", () => {
    it("renders a clean flat dark canvas with no photo on authenticated routes", () => {
        const {container} = render(
            <MemoryRouter initialEntries={["/dashboard"]}>
                <AppBackdrop/>
            </MemoryRouter>,
        );

        expect(container.querySelector(".app-backdrop--canvas")).toBeTruthy();
        expect(container.querySelector("picture")).toBeNull();
        expect(container.querySelector("img")).toBeNull();
    });

    it("keeps the subtle atmospheric photo on public and forceCinematic screens", () => {
        const {container: publicContainer} = render(
            <MemoryRouter initialEntries={["/login"]}>
                <AppBackdrop/>
            </MemoryRouter>,
        );
        expect(publicContainer.querySelector(".app-backdrop--cinematic")).toBeTruthy();
        expect(publicContainer.querySelector("img")).toBeTruthy();

        const {container: forcedContainer} = render(
            <MemoryRouter initialEntries={["/dashboard"]}>
                <AppBackdrop forceCinematic/>
            </MemoryRouter>,
        );
        expect(forcedContainer.querySelector(".app-backdrop--cinematic")).toBeTruthy();
        expect(forcedContainer.querySelector("img")).toBeTruthy();
    });
});
