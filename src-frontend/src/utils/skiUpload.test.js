import {describe, expect, it} from "vitest";
import {buildSkiCardForm, skiCardError, SKI_PHOTO_MAX_BYTES} from "./skiUpload";

describe("buildSkiCardForm", () => {
    it("compresses each photo before it is attached", async () => {
        const seen = [];
        const form = await buildSkiCardForm(
            "split",
            [{name: "slope.heic", size: 8_000_000}, {name: "evening.heic", size: 7_000_000}],
            async (file) => {
                seen.push(file.name);
                const name = file.name.replace(/\.heic$/, ".jpg");
                return new File(["jpeg"], name, {type: "image/jpeg"});
            },
        );
        expect(seen).toEqual(["slope.heic", "evening.heic"]);
        expect(form.get("kind")).toBe("split");
        expect(form.get("image")).toBeInstanceOf(File);
        expect(form.get("image").type).toBe("image/jpeg");
        expect(form.get("image_b").name).toBe("evening.jpg");
    });

    it("turns a second postcard on the same day into a sentence", () => {
        expect(skiCardError({data: {code: "already", detail: "already"}})).toMatch(/already added/i);
        expect(skiCardError({data: {code: "need_two"}})).toMatch(/both/i);
        expect(skiCardError({code: "too_large", message: "That photo is too large. Try a smaller one."}))
            .toMatch(/too large/i);
    });

    it("refuses a file that is still over the server limit", async () => {
        await expect(buildSkiCardForm(
            "hut",
            [{name: "huge.jpg", size: SKI_PHOTO_MAX_BYTES + 1}],
            async (file) => file,
        )).rejects.toMatchObject({code: "too_large"});
    });
});
