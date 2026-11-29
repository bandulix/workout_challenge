// @vitest-environment jsdom
import {describe, expect, it, vi} from "vitest";
import {INSTAGRAM, coverBox, deliverInstagramFile, photoFrame} from "./instagramPostcard";

describe("Instagram postcard sizes", () => {
    it("uses story and feed pixels with room for the app chrome", () => {
        expect(INSTAGRAM.story).toMatchObject({width: 1080, height: 1920});
        expect(INSTAGRAM.feed).toMatchObject({width: 1080, height: 1350});
        const story = photoFrame("story");
        expect(story.y).toBeGreaterThanOrEqual(200);
        expect(story.y + story.height).toBeLessThanOrEqual(1920 - 250);
        expect(story.x).toBeGreaterThanOrEqual(60);
        const feed = photoFrame("feed");
        expect(feed.width).toBe(1080 - INSTAGRAM.feed.marginX * 2);
        expect(feed.height).toBeGreaterThan(800);
    });

    it("covers the safe frame without stretching a wide photo", () => {
        const frame = {x: 10, y: 20, width: 100, height: 200};
        const box = coverBox(200, 100, frame);
        expect(box.h).toBeCloseTo(200);
        expect(box.w).toBeGreaterThan(frame.width);
        expect(box.y).toBeCloseTo(frame.y);
    });
});

describe("deliverInstagramFile", () => {
    const file = new File(["jpeg"], "instagram-story-2026-11-29.jpg", {type: "image/jpeg"});

    it("hands the file to the share sheet and does not download it", async () => {
        const share = vi.fn(() => Promise.resolve());
        navigator.canShare = () => true;
        navigator.share = share;
        const click = vi.spyOn(HTMLAnchorElement.prototype, "click");
        await expect(deliverInstagramFile(file, {title: "Zermatt"})).resolves.toBe("shared");
        expect(share).toHaveBeenCalledWith(expect.objectContaining({files: [file], title: "Zermatt"}));
        expect(click).not.toHaveBeenCalled();
        click.mockRestore();
    });

    it("saves the image when the browser cannot share a file", async () => {
        navigator.canShare = undefined;
        navigator.share = undefined;
        const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
        await expect(deliverInstagramFile(file, {title: "Zermatt"})).resolves.toBe("saved");
        expect(click).toHaveBeenCalled();
        click.mockRestore();
    });

    it("leaves a cancelled share sheet alone", async () => {
        navigator.canShare = () => true;
        const abort = new Error("cancel");
        abort.name = "AbortError";
        navigator.share = vi.fn(() => Promise.reject(abort));
        const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
        await expect(deliverInstagramFile(file)).rejects.toMatchObject({name: "AbortError"});
        expect(click).not.toHaveBeenCalled();
        click.mockRestore();
    });
});
