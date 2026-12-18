import React, {useMemo, useState} from "react";
import {Download, Image as ImageIcon, Share2} from "lucide-react";
import {OverlaySheet} from "../forms/basicComponents";
import {useProtectedImage} from "../utils/protectedMedia";
import {
    buildWorkoutShareData,
    downloadRecapFile,
    renderWorkoutRecapPng,
    shareWorkoutRecapCard,
} from "../utils/shareCard";
import {toast} from "../utils/toasts";

export default function ShareMomentModal({
    title,
    athleteName,
    competitionName,
    stats,
    roast,
    personaName,
    imageUrl,
    onClose,
}) {
    const data = useMemo(
        () => buildWorkoutShareData({title, athleteName, competitionName, stats, roast, personaName, imageUrl}),
        [title, athleteName, competitionName, stats, roast, personaName, imageUrl],
    );
    const {src: photoSrc} = useProtectedImage(data.imageUrl, "card");
    const [includePhoto, setIncludePhoto] = useState(Boolean(imageUrl));
    const [busy, setBusy] = useState(false);

    const showPhoto = Boolean(includePhoto && photoSrc);

    async function generateCard() {
        return renderWorkoutRecapPng({
            ...data,
            imageSrc: showPhoto ? photoSrc : null,
        });
    }

    async function handleShare() {
        setBusy(true);
        try {
            const rendered = await generateCard();
            const caption = [
                `${data.athleteName} · ${data.title}`,
                data.roastLine ? `“${data.roastLine}” — ${data.personaName}` : "",
            ].filter(Boolean).join("\n");
            await shareWorkoutRecapCard({
                title: `${data.athleteName} · ${data.title}`,
                text: caption,
                file: rendered?.file,
                blob: rendered?.blob,
            });
        } catch {
            toast.error("Could not build the recap card.");
        } finally {
            setBusy(false);
        }
    }

    async function handleDownload() {
        setBusy(true);
        try {
            const rendered = await generateCard();
            if (!rendered?.blob) {
                toast.error("Could not render PNG.");
                return;
            }
            downloadRecapFile(rendered.blob, "workout-recap.png");
            toast.success("Downloaded recap PNG.");
        } catch {
            toast.error("Could not download PNG.");
        } finally {
            setBusy(false);
        }
    }

    return (
        <OverlaySheet title="Share recap card" onClose={onClose} zClass="z-[80]" labelledBy="share-moment-title">
            <div className="space-y-4">
                {/* Live dark + volt recap card preview */}
                <div
                    data-testid="share-recap-preview"
                    className="overflow-hidden rounded-[22px] border border-white/12 bg-[#0b0b0c] text-white"
                >
                    <div className="h-1.5 w-full bg-volt-400" aria-hidden="true"/>
                    {showPhoto && (
                        <div className="relative h-48 w-full overflow-hidden bg-ink-950">
                            <img src={photoSrc} alt={`${data.athleteName}'s ${data.title}`} className="h-full w-full object-cover"/>
                            <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#0b0b0c] to-transparent" aria-hidden="true"/>
                        </div>
                    )}
                    <div className="space-y-3 p-4">
                        <div>
                            <p className="t-label text-volt-400">
                                Workout Challenge{data.competitionName ? ` · ${data.competitionName}` : ""}
                            </p>
                            <p className="mt-1 text-xs font-semibold text-muted">{data.athleteName}</p>
                            <h3 className="font-display text-2xl uppercase tracking-wide text-white">{data.title}</h3>
                        </div>

                        {data.stats.length > 0 && (
                            <div className="grid grid-cols-3 gap-2 rounded-2xl border border-white/10 bg-[#151517] px-3 py-2.5">
                                {data.stats.map((stat) => {
                                    const isPoints = String(stat.label || "").toLowerCase() === "points";
                                    return (
                                        <div key={stat.label} className="min-w-0">
                                            <p
                                                className="t-stat text-lg font-extrabold leading-tight"
                                                style={{color: isPoints ? "var(--volt)" : "#f4f4f5"}}
                                            >
                                                {stat.value}
                                                {stat.unit ? <span className="ml-0.5 text-[11px] font-semibold text-muted">{stat.unit}</span> : null}
                                            </p>
                                            <p className="t-label text-muted">{stat.label}</p>
                                        </div>
                                    );
                                })}
                            </div>
                        )}

                        {data.roastLine && (
                            <blockquote className="rounded-2xl border-l-4 border-volt-400 bg-[#1e1e21] px-3.5 py-2.5">
                                <p className="text-sm leading-snug text-white">“{data.roastLine}”</p>
                                <p className="mt-1 text-[11px] font-bold uppercase tracking-wider text-volt-400">
                                    — {data.personaName}
                                </p>
                            </blockquote>
                        )}
                    </div>
                </div>

                {photoSrc && (
                    <button
                        type="button"
                        aria-pressed={includePhoto}
                        onClick={() => setIncludePhoto((v) => !v)}
                        className="inline-flex min-h-[44px] items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3.5 text-xs font-bold text-white"
                    >
                        <ImageIcon className="h-3.5 w-3.5 text-volt-400" aria-hidden="true"/>
                        {includePhoto ? "Photo included" : "Stats only"}
                    </button>
                )}

                <div className="flex flex-wrap gap-2">
                    <button
                        type="button"
                        disabled={busy}
                        onClick={handleShare}
                        className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-2 btn-plate px-4 py-2.5 text-sm font-bold disabled:opacity-50"
                    >
                        <Share2 className="h-4 w-4" aria-hidden="true"/>
                        {busy ? "Preparing…" : "Share"}
                    </button>
                    <button
                        type="button"
                        disabled={busy}
                        onClick={handleDownload}
                        className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-2 btn-plate-ink px-4 py-2.5 text-sm font-bold disabled:opacity-50"
                    >
                        <Download className="h-4 w-4" aria-hidden="true"/>
                        Download PNG
                    </button>
                </div>
            </div>
        </OverlaySheet>
    );
}
