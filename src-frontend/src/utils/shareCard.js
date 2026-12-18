import {Directory, Filesystem} from "@capacitor/filesystem";
import {Share} from "@capacitor/share";
import {fetchProtectedImage} from "./protectedMedia";
import {isNativeApp} from "./platform";
import {toast} from "./toasts";

const CARD_W = 1080;
const CARD_H = 1350;

function wrapLines(ctx, text, maxWidth) {
    const words = String(text || "").split(/\s+/).filter(Boolean);
    const lines = [];
    let line = "";
    for (const word of words) {
        const next = line ? `${line} ${word}` : word;
        if (ctx.measureText(next).width > maxWidth && line) {
            lines.push(line);
            line = word;
        } else {
            line = next;
        }
    }
    if (line) lines.push(line);
    return lines.slice(0, 8);
}

function loadImage(src) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = reject;
        img.src = src;
    });
}

async function composeCard({title, text, imageSrc}) {
    const canvas = document.createElement("canvas");
    canvas.width = CARD_W;
    canvas.height = CARD_H;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#0b0b0c";
    ctx.fillRect(0, 0, CARD_W, CARD_H);

    if (imageSrc) {
        try {
            const img = await loadImage(imageSrc);
            const scale = Math.max(CARD_W / img.width, (CARD_H * 0.72) / img.height);
            const w = img.width * scale;
            const h = img.height * scale;
            ctx.drawImage(img, (CARD_W - w) / 2, 0, w, h);
        } catch (err) {
            // Caption-only card if the picture cannot load.
        }
    }

    const fadeTop = CARD_H * 0.52;
    const fade = ctx.createLinearGradient(0, fadeTop, 0, CARD_H);
    fade.addColorStop(0, "rgba(11,11,12,0)");
    fade.addColorStop(0.35, "rgba(11,11,12,0.75)");
    fade.addColorStop(1, "#0b0b0c");
    ctx.fillStyle = fade;
    ctx.fillRect(0, fadeTop, CARD_W, CARD_H - fadeTop);

    ctx.fillStyle = "#d7ff3e";
    ctx.font = "700 36px ui-sans-serif, system-ui, sans-serif";
    ctx.fillText("WORKOUT CHALLENGE", 64, CARD_H - 280);

    ctx.fillStyle = "#f4f4f5";
    ctx.font = "800 52px ui-sans-serif, system-ui, sans-serif";
    const titleLines = wrapLines(ctx, title || "", CARD_W - 128);
    let y = CARD_H - 220;
    for (const line of titleLines.slice(0, 2)) {
        ctx.fillText(line, 64, y);
        y += 60;
    }

    ctx.fillStyle = "#d4d4d8";
    ctx.font = "500 36px ui-sans-serif, system-ui, sans-serif";
    for (const line of wrapLines(ctx, text || "", CARD_W - 128)) {
        ctx.fillText(line, 64, y);
        y += 46;
    }

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (!blob) return null;
    return new File([blob], "workout-share.jpg", {type: "image/jpeg"});
}

function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => {
            const dataUrl = String(reader.result || "");
            const comma = dataUrl.indexOf(",");
            resolve(comma >= 0 ? dataUrl.slice(comma + 1) : dataUrl);
        };
        reader.onerror = reject;
        reader.readAsDataURL(blob);
    });
}

function shareCanceled(err) {
    const name = err?.name || "";
    const msg = String(err?.message || "").toLowerCase();
    return name === "AbortError" || msg.includes("cancel") || msg.includes("abort");
}

async function shareOnNative({title, text, file}) {
    const payload = {
        title: title || "Workout Challenge",
        text: text || "",
        dialogTitle: "Share",
    };
    if (file) {
        const base64 = await blobToBase64(file);
        const saved = await Filesystem.writeFile({
            path: `share/${file.name}`,
            data: base64,
            directory: Directory.Cache,
            recursive: true,
        });
        if (saved?.uri) payload.files = [saved.uri];
    }
    await Share.share(payload);
}

async function shareOnWeb({title, text, file}) {
    const shareTitle = title || "Workout Challenge";
    if (file && navigator.share) {
        try {
            await navigator.share({title: shareTitle, text, files: [file]});
            return;
        } catch (err) {
            if (shareCanceled(err)) throw err;
        }
    }
    if (navigator.share) {
        await navigator.share({title: shareTitle, text});
        return;
    }
    throw new Error("no-share");
}

export async function sharePostCard({title, text, imageUrl}) {
    const caption = [title, text].filter(Boolean).join("\n");
    let file = null;
    if (imageUrl) {
        const src = await fetchProtectedImage(imageUrl);
        if (src) file = await composeCard({title, text, imageSrc: src});
    }
    if (!file) file = await composeCard({title, text, imageSrc: null});

    try {
        if (isNativeApp()) {
            await shareOnNative({title, text: caption, file});
            return;
        }
        await shareOnWeb({title, text: caption, file});
    } catch (err) {
        if (shareCanceled(err)) return;
        try {
            if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(caption);
            toast("Copied the text.");
        } catch {
            toast.error("Could not share.");
        }
    }
}

export function firstRoastLine(text, maxChars = 140) {
    const cleaned = String(text || "").replace(/\s+/g, " ").trim();
    if (!cleaned) return "";
    if (cleaned.length <= maxChars) return cleaned;
    const sentenceEnd = cleaned.search(/[.!?](?:\s|$)/);
    if (sentenceEnd > 18 && sentenceEnd + 1 <= maxChars) {
        return cleaned.slice(0, sentenceEnd + 1).trim();
    }
    return `${cleaned.slice(0, maxChars - 1).trimEnd()}…`;
}

export function buildWorkoutShareData({
    title = "Workout",
    athleteName = "Athlete",
    competitionName = "",
    stats = [],
    roast = "",
    personaName = "Coach",
    imageUrl = null,
} = {}) {
    return {
        title: String(title || "Workout"),
        athleteName: String(athleteName || "Athlete"),
        competitionName: String(competitionName || ""),
        stats: Array.isArray(stats) ? stats.slice(0, 3) : [],
        roastLine: firstRoastLine(roast),
        personaName: String(personaName || "Coach"),
        imageUrl: imageUrl || null,
    };
}

function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
}

export async function renderWorkoutRecapPng({
    title = "Workout",
    athleteName = "Athlete",
    competitionName = "",
    stats = [],
    roastLine = "",
    personaName = "Coach",
    imageSrc = null,
} = {}) {
    const canvas = document.createElement("canvas");
    canvas.width = CARD_W;
    canvas.height = CARD_H;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    // Canvas backdrop
    ctx.fillStyle = "#0b0b0c";
    ctx.fillRect(0, 0, CARD_W, CARD_H);

    // Subtle top volt accent rule
    ctx.fillStyle = "#d7ff3e";
    ctx.fillRect(0, 0, CARD_W, 8);

    let hasPhoto = false;
    if (imageSrc) {
        try {
            const img = await loadImage(imageSrc);
            const photoH = Math.round(CARD_H * 0.56);
            const scale = Math.max(CARD_W / img.width, photoH / img.height);
            const w = img.width * scale;
            const h = img.height * scale;
            ctx.save();
            ctx.beginPath();
            ctx.rect(0, 8, CARD_W, photoH);
            ctx.clip();
            ctx.drawImage(img, (CARD_W - w) / 2, 8 + (photoH - h) / 2, w, h);
            ctx.restore();

            const fade = ctx.createLinearGradient(0, photoH * 0.45, 0, photoH + 16);
            fade.addColorStop(0, "rgba(11,11,12,0)");
            fade.addColorStop(0.65, "rgba(11,11,12,0.82)");
            fade.addColorStop(1, "#0b0b0c");
            ctx.fillStyle = fade;
            ctx.fillRect(0, photoH * 0.45, CARD_W, photoH * 0.65);
            hasPhoto = true;
        } catch {
            hasPhoto = false;
        }
    }

    const padX = 64;
    let y = hasPhoto ? Math.round(CARD_H * 0.56) : 140;

    // Eyebrow
    ctx.fillStyle = "#d7ff3e";
    ctx.font = "800 30px ui-sans-serif, system-ui, sans-serif";
    const kicker = competitionName ? `WORKOUT CHALLENGE · ${competitionName.toUpperCase()}` : "WORKOUT CHALLENGE";
    ctx.fillText(kicker.slice(0, 44), padX, y);
    y += 66;

    // Athlete + Title
    ctx.fillStyle = "#b4bac4";
    ctx.font = "700 36px ui-sans-serif, system-ui, sans-serif";
    ctx.fillText(athleteName, padX, y);
    y += 74;

    ctx.fillStyle = "#f4f4f5";
    ctx.font = "900 72px ui-sans-serif, system-ui, sans-serif";
    for (const line of wrapLines(ctx, title, CARD_W - padX * 2).slice(0, 2)) {
        ctx.fillText(line, padX, y);
        y += 80;
    }

    // 3-stat dark + volt bar
    y += 18;
    const statBoxH = 156;
    drawRoundedRect(ctx, padX, y, CARD_W - padX * 2, statBoxH, 28);
    ctx.fillStyle = "#151517";
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.12)";
    ctx.lineWidth = 2;
    ctx.stroke();

    const safeStats = stats.length ? stats.slice(0, 3) : [{label: "Session", value: "Logged", unit: ""}];
    const colW = (CARD_W - padX * 2) / safeStats.length;
    safeStats.forEach((stat, idx) => {
        const cx = padX + idx * colW + 32;
        const isPoints = String(stat.label || "").toLowerCase() === "points";
        ctx.fillStyle = isPoints ? "#d7ff3e" : "#f4f4f5";
        ctx.font = "900 54px ui-sans-serif, system-ui, sans-serif";
        const valStr = `${stat.value ?? "—"}${stat.unit ? ` ${stat.unit}` : ""}`;
        ctx.fillText(valStr, cx, y + 78);
        ctx.fillStyle = "#b4bac4";
        ctx.font = "700 26px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(String(stat.label || "").toUpperCase(), cx, y + 122);
    });
    y += statBoxH + 36;

    // 1-line coach roast card
    if (roastLine) {
        ctx.font = "600 36px ui-sans-serif, system-ui, sans-serif";
        const roastLines = wrapLines(ctx, `“${roastLine}”`, CARD_W - padX * 2 - 72).slice(0, 3);
        const quoteH = Math.max(150, 74 + roastLines.length * 48);
        drawRoundedRect(ctx, padX, y, CARD_W - padX * 2, quoteH, 24);
        ctx.fillStyle = "#1e1e21";
        ctx.fill();

        // Volt left accent bar
        ctx.fillStyle = "#d7ff3e";
        ctx.fillRect(padX, y + 20, 8, quoteH - 40);

        ctx.fillStyle = "#f4f4f5";
        let qy = y + 58;
        for (const line of roastLines) {
            ctx.fillText(line, padX + 36, qy);
            qy += 48;
        }
        ctx.fillStyle = "#d7ff3e";
        ctx.font = "700 26px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(`— ${personaName}`, padX + 36, y + quoteH - 26);
    }

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) return null;
    const file = new File([blob], "workout-recap.png", {type: "image/png"});
    return {blob, file, dataUrl: canvas.toDataURL("image/png")};
}

export function downloadRecapFile(blob, filename = "workout-recap.png") {
    if (!blob) return false;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return true;
}

export async function shareWorkoutRecapCard({title, text, file, blob}) {
    const shareFile = file || (blob ? new File([blob], "workout-recap.png", {type: "image/png"}) : null);
    try {
        if (isNativeApp()) {
            await shareOnNative({title, text, file: shareFile});
            return "shared";
        }
        await shareOnWeb({title, text, file: shareFile});
        return "shared";
    } catch (err) {
        if (shareCanceled(err)) return "canceled";
        if (blob || shareFile) {
            downloadRecapFile(blob || shareFile, "workout-recap.png");
            toast.success("Saved PNG recap card.");
            return "downloaded";
        }
        toast.error("Could not share.");
        return "failed";
    }
}
