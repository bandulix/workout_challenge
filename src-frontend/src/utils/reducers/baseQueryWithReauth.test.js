import {describe, expect, it} from "vitest";
import {setJsonContentType} from "./baseQueryWithReauth";

describe("setJsonContentType", () => {
    it("leaves multipart uploads without a content type so the boundary survives", () => {
        const headers = new Headers({"Content-Type": "text/plain"});
        const body = new FormData();
        body.append("kind", "hut");
        setJsonContentType(headers, {body});
        expect(headers.has("Content-Type")).toBe(false);
    });

    it("strips the skip marker and any forced json type", () => {
        const headers = new Headers({
            "X-Skip-Content-Type": "1",
            "Content-Type": "application/json",
        });
        setJsonContentType(headers, {body: new FormData()});
        expect(headers.has("X-Skip-Content-Type")).toBe(false);
        expect(headers.has("Content-Type")).toBe(false);
    });

    it("keeps json for ordinary request bodies", () => {
        const headers = new Headers();
        setJsonContentType(headers, {body: {amount: 1}});
        expect(headers.get("Content-Type")).toBe("application/json");
    });
});
