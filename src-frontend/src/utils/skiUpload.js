import {compressImage} from "./imageCompress";
import {errText} from "./errors";

const SKI_CARD_ERRORS = {
    already: "You already added that photo for this resort day.",
    need_two: "Add both the slope photo and the evening photo.",
    need_photo: "A photo is required.",
    bad_kind: "That photo could not be saved.",
    bad_image: "That file is not a photo the server can save.",
    rate: "Too many photos today. Try again later.",
    not_champ: "Only a champ can add a coronation selfie.",
    save_failed: "That photo could not be saved. The rest of the challenge is still here.",
};

export function skiCardError(err, fallback = "That photo could not be saved. The rest of the challenge is still here.") {
    if (err?.code && SKI_CARD_ERRORS[err.code]) return SKI_CARD_ERRORS[err.code];
    if (err?.code === "too_large" || err?.code === "bad_type") return err.message;
    const code = err?.data?.code;
    if (code && SKI_CARD_ERRORS[code]) return SKI_CARD_ERRORS[code];
    return errText(err, fallback);
}

// Same ceiling the server enforces (workout_challenge.images._MAX_BYTES).
// Client compression should land far under it; this is the last stop
// before nginx answers 413 and the photo never reaches Django.
export const SKI_PHOTO_MAX_BYTES = 5 * 1024 * 1024;

export async function buildSkiCardForm(kind, files, compress = compressImage) {
    if (!files?.[0]) {
        const error = new Error("A photo is required.");
        error.code = "need_photo";
        throw error;
    }
    const image = await compress(files[0]);
    const imageB = files[1] ? await compress(files[1]) : null;
    const tooBig = [image, imageB].filter(Boolean).some((file) => file.size > SKI_PHOTO_MAX_BYTES);
    if (tooBig) {
        const error = new Error("That photo is too large. Try a smaller one.");
        error.code = "too_large";
        throw error;
    }
    const body = new FormData();
    body.append("kind", kind);
    body.append("image", image);
    if (imageB) body.append("image_b", imageB);
    return body;
}
