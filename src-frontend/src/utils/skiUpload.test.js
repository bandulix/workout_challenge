import {describe, expect, it} from "vitest";
import {buildSkiCardForm, SKI_PHOTO_MAX_BYTES} from "./skiUpload";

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

    it("refuses a file that is still over the server limit", async () => {
        await expect(buildSkiCardForm(
            "hut",
            [{name: "huge.jpg", size: SKI_PHOTO_MAX_BYTES + 1}],
            async (file) => file,
        )).rejects.toMatchObject({code: "too_large"});
    });
});
