/**
 * Instagram-sized exports of a hut postcard.
 * Sharing always stops at the system share sheet. Nothing is posted by itself.
 */
import {Directory, Filesystem} from "@capacitor/filesystem";
import {Share} from "@capacitor/share";
import {isNativeApp} from "./platform";

export const INSTAGRAM = {
    story: {width: 1080, height: 1920, marginX: 120, marginTop: 250, marginBottom: 320},
    feed: {width: 1080, height: 1350, marginX: 72, marginTop: 80, marginBottom: 180},
};

export function photoFrame(format) {
    const spec = INSTAGRAM[format] || INSTAGRAM.feed;
    return {
        x: spec.marginX,
        y: spec.marginTop,
        width: spec.width - spec.marginX * 2,
        height: spec.height - spec.marginTop - spec.marginBottom,
    };
}

export function coverBox(srcW, srcH, frame) {
    const scale = Math.max(frame.width / Math.max(1, srcW), frame.height / Math.max(1, srcH));
    const w = srcW * scale;
    const h = srcH * scale;
    return {
        x: frame.x + (frame.width - w) / 2,
        y: frame.y + (frame.height - h) / 2,
        w,
        h,
    };
}

export function containBox(srcW, srcH, frame) {
    const scale = Math.min(frame.width / Math.max(1, srcW), frame.height / Math.max(1, srcH));
    const w = srcW * scale;
    const h = srcH * scale;
    return {
        x: frame.x + (frame.width - w) / 2,
        y: frame.y + (frame.height - h) / 2,
        w,
        h,
    };
}

function loadImage(src) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = reject;
        img.src = src;
    });
}

export function renderInstagramPostcard(image, {format = "feed", place = "", challenge = "", date = "", title = "", line = "", hydration = ""} = {}) {
    const spec = INSTAGRAM[format] || INSTAGRAM.feed;
    const canvas = document.createElement("canvas");
    canvas.width = spec.width;
    canvas.height = spec.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return canvas;
    ctx.fillStyle = "#1c140c";
    ctx.fillRect(0, 0, spec.width, spec.height);
    const frame = photoFrame(format);
    const box = containBox(image.width || 1, image.height || 1, frame);
    ctx.drawImage(image, box.x, box.y, box.w, box.h);
    // The postcard already carries the date and the joke. A small line
    // sits in the top margin, clear of Instagram's buttons.
    ctx.fillStyle = "rgba(245,236,214,0.7)";
    ctx.font = "500 28px Liberation Serif, DejaVu Serif, serif";
    const mark = [title, date || place, challenge].filter(Boolean).slice(0, 2).join(" · ");
    if (mark) ctx.fillText(mark, frame.x, Math.max(48, frame.y - 36));
    if (hydration) {
        ctx.font = "500 24px Liberation Serif, DejaVu Serif, serif";
        ctx.fillStyle = "rgba(245,236,214,0.55)";
        ctx.fillText(hydration, frame.x, frame.y + frame.height + 48);
    }
    if (line && !title) ctx.fillText(line, frame.x, frame.y + frame.height + 84);
    return canvas;
}

export async function renderInstagramFile(image, options) {
    const canvas = renderInstagramPostcard(image, options);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
    if (!blob) throw new Error("export");
    const format = options.format === "story" ? "story" : "feed";
    const day = options.date || "ski";
    return new File([blob], `instagram-${format}-${day}.jpg`, {type: "image/jpeg"});
}

export function downloadFile(file) {
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => {
            const data = String(reader.result || "");
            const comma = data.indexOf(",");
            resolve(comma >= 0 ? data.slice(comma + 1) : data);
        };
        reader.onerror = reject;
        reader.readAsDataURL(blob);
    });
}

async function shareNative(file, title, text) {
    const base64 = await blobToBase64(file);
    const saved = await Filesystem.writeFile({
        path: `share/${file.name}`,
        data: base64,
        directory: Directory.Cache,
        recursive: true,
    });
    await Share.share({
        title,
        text,
        dialogTitle: "Share",
        files: saved?.uri ? [saved.uri] : undefined,
    });
}

export function canShareFiles(file) {
    return typeof navigator.canShare === "function" && navigator.canShare({files: [file]});
}

/** Returns "shared" after the system sheet, or "saved" when the file was downloaded instead. */
export async function deliverInstagramFile(file, {title = "", text = ""} = {}) {
    if (isNativeApp()) {
        await shareNative(file, title, text);
        return "shared";
    }
    if (canShareFiles(file) && typeof navigator.share === "function") {
        await navigator.share({files: [file], title, text});
        return "shared";
    }
    downloadFile(file);
    return "saved";
}

export async function shareHutPostcard({imageSrc, format, place, challenge, date, title, line, hydration}) {
    const image = await loadImage(imageSrc);
    const file = await renderInstagramFile(image, {format, place, challenge, date, title, line, hydration});
    const shareTitle = [place, date].filter(Boolean).join(" · ") || "Postcard";
    return deliverInstagramFile(file, {
        title: shareTitle,
        text: [shareTitle, title, line, hydration, challenge].filter(Boolean).join("\n"),
    });
}
