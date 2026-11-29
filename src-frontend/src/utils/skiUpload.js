import {compressImage} from "./imageCompress";
import {errText} from "./errors";
import {skiT} from "./skiI18n";

const SKI_CARD_ERRORS = {
    already: "photoAlready",
    need_two: "photoNeedTwo",
    need_photo: "photoTryAgain",
    bad_kind: "photoTryAgain",
    bad_image: "photoBadType",
    rate: "photoRate",
    not_champ: "photoTryAgain",
    save_failed: "photoTryAgain",
    too_large: "photoTooLarge",
    bad_type: "photoBadType",
};

export function skiCardError(err, fallback, lang = "en") {
    const backup = fallback || skiT(lang, "photoTryAgain");
    const code = err?.code || err?.data?.code;
    if (code && SKI_CARD_ERRORS[code]) return skiT(lang, SKI_CARD_ERRORS[code]);
    return errText(err, backup);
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
