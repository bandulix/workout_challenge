import {useEffect, useRef, useState} from "react";
import {Camera, Download, Image as ImageIcon, Minus, Plus, Share2, X} from "lucide-react";
import {shareText} from "../utils/skiweek";
import {skiLocale, skiT} from "../utils/skiI18n";
import {clockHHMM, getSiteTimeZone} from "../utils/siteTime";
import {fetchProtectedImage, useProtectedImage} from "../utils/protectedMedia";
import {shareHutPostcard} from "../utils/instagramPostcard";
import {displayCoachText} from "../utils/coachText";
import {Isolate} from "../utils/miscellaneous";
import {BreathMeterButton} from "./BreathMeter";
import {prefersReducedMotion} from "../utils/motion";

const TAP_GAP_MS = 450;
const UNDO_FOR_MS = 6000;

export function SambucaCounter({count = 0, pointsEach = 0, onAdd, onUndo, lang = "en"}) {
    const server = Math.max(0, Number(count) || 0);
    const serverRef = useRef(server);
    serverRef.current = server;
    const [shown, setShown] = useState(server);
    const [hint, setHint] = useState("");
    const [flash, setFlash] = useState(false);
    const [undoUntil, setUndoUntil] = useState(0);
    const [tick, setTick] = useState(0);
    const confirmNext = useRef(false);
    const addLock = useRef(false);
    const tapId = useRef(0);
    const inflight = useRef(0);
    const chain = useRef(Promise.resolve());

    useEffect(() => {
        if (inflight.current === 0) setShown(server);
    }, [server]);

    useEffect(() => {
        if (!hint) return undefined;
        const timer = setTimeout(() => setHint((current) => (current === hint ? "" : current)), 1600);
        return () => clearTimeout(timer);
    }, [hint]);

    useEffect(() => {
        if (undoUntil <= Date.now()) return undefined;
        const timer = setTimeout(() => setTick((n) => n + 1), Math.max(0, undoUntil - Date.now()) + 30);
        return () => clearTimeout(timer);
    }, [undoUntil, tick]);

    function enqueue(task) {
        const run = chain.current.then(task, task);
        chain.current = run.then(() => {}, () => {});
        return run;
    }

    function haptic() {
        if (prefersReducedMotion() || typeof navigator === "undefined") return;
        try {
            navigator.vibrate?.(12);
        } catch {
            /* WebViews without vibration stay quiet. The flash still confirms the tap. */
        }
    }

    async function add() {
        if (addLock.current || !onAdd) return;
        addLock.current = true;
        const mine = ++tapId.current;
        const confirm = confirmNext.current;
        confirmNext.current = false;
        inflight.current += 1;
        setShown((value) => value + 1);
        setFlash(true);
        haptic();
        let saved = false;
        try {
            await enqueue(() => onAdd(1, confirm));
            saved = true;
            setUndoUntil(Date.now() + UNDO_FOR_MS);
            setHint(skiT(lang, "added"));
        } catch (err) {
            setShown((value) => Math.max(0, value - 1));
            if (err?.status === 409 && err?.data?.code === "confirm_sambuca") {
                confirmNext.current = true;
                setHint(skiT(lang, "confirmSip"));
                // The next tap is the confirmation the server asked for,
                // not a second accidental hit.
                addLock.current = false;
                tapId.current += 1;
            } else {
                setHint(skiT(lang, "sipFailed"));
            }
        } finally {
            inflight.current = Math.max(0, inflight.current - 1);
            if (!saved && inflight.current === 0) setShown(serverRef.current);
            setTimeout(() => {
                if (tapId.current === mine) addLock.current = false;
                setFlash(false);
            }, TAP_GAP_MS);
        }
    }

    async function undo() {
        if (!onUndo || shown <= 0) return;
        inflight.current += 1;
        setShown((value) => Math.max(0, value - 1));
        setUndoUntil(0);
        confirmNext.current = false;
        let saved = false;
        try {
            await enqueue(() => onUndo());
            saved = true;
        } catch {
            setShown((value) => value + 1);
            setHint(skiT(lang, "sipFailed"));
        } finally {
            inflight.current = Math.max(0, inflight.current - 1);
            if (!saved && inflight.current === 0) setShown(serverRef.current);
        }
    }

    const undoFresh = undoUntil > Date.now();
    const each = Number(pointsEach) || 0;
    return (
        <div className="ski-tap" data-undo={undoFresh ? "fresh" : undefined}>
            <div className="ski-tap-count">
                <strong className="ski-num" aria-live="polite">{shown}</strong>
                <span>{skiT(lang, "sambuca")}</span>
                {each > 0 && <span className="ski-tap-pts">{each} pts</span>}
            </div>
            <button
                type="button"
                className={"ski-tap-plus" + (flash ? " is-flash" : "")}
                aria-label={skiT(lang, "addOne")}
                onClick={add}
            >
                +1
            </button>
            <button
                type="button"
                className="ski-tap-minus"
                aria-label={undoFresh ? skiT(lang, "undo") : skiT(lang, "minusOne")}
                disabled={shown <= 0 || !onUndo}
                onClick={undo}
            >
                −1
            </button>
            {hint ? <p className="ski-tap-hint" role="status">{hint}</p> : null}
        </div>
    );
}

const PILLS = [
    {id: "punkte", key: "points"},
    {id: "piste", key: "piste"},
    {id: "sambuca", key: "sambuca"},
];

function pillValue(row, pill) {
    if (pill === "sambuca") return row.sambuca;
    // Vertical metres can be 0 on a scored ski log. The Piste tab is the
    // points, the same number that is already inside the total.
    if (pill === "piste") return Math.round(row.piste_points || 0);
    return Math.round(row.punkte || 0);
}

function YellowSipList({sips, viewerId, lang, onRaise, onAck}) {
    const [draftId, setDraftId] = useState(null);
    const [reason, setReason] = useState("");
    const [busy, setBusy] = useState(false);
    const rows = Array.isArray(sips) ? sips : [];
    if (!rows.length) return null;
    async function send(entryId) {
        if (busy || !onRaise) return;
        setBusy(true);
        try {
            await onRaise(entryId, reason.trim());
            setDraftId(null);
            setReason("");
        } finally {
            setBusy(false);
        }
    }
    async function ack(cardId) {
        if (busy || !onAck) return;
        setBusy(true);
        try {
            await onAck(cardId);
        } finally {
            setBusy(false);
        }
    }
    return (
        <section className="ski-sips" aria-label={skiT(lang, "yellowSips")}>
            <p className="ski-kicker">{skiT(lang, "yellowSips")}</p>
            <ul>
                {rows.map((sip) => {
                    const card = sip.card;
                    const mine = viewerId != null && Number(sip.user_id) === Number(viewerId);
                    const open = card?.status === "open";
                    const upheld = Boolean(sip.discounted || card?.status === "upheld");
                    return (
                        <li key={sip.id} className={"ski-sip" + (upheld ? " is-out" : "")} data-sip={sip.id}>
                            <span className="ski-sip-who">{sip.name || sip.username} · +{sip.amount}</span>
                            {upheld && <span className="ski-card-badge">{skiT(lang, "yellowBadge")}</span>}
                            {open && (
                                <span className="ski-meta">
                                    {skiT(lang, "yellowVotes", {acks: card.acks, needed: card.needed})}
                                </span>
                            )}
                            {card?.reason ? <span className="ski-sip-reason">{card.reason}</span> : null}
                            {!card && !mine && onRaise && (
                                draftId === sip.id ? (
                                    <span className="ski-sip-draft">
                                        <input
                                            value={reason}
                                            maxLength={140}
                                            aria-label={skiT(lang, "yellowReason")}
                                            placeholder={skiT(lang, "yellowReason")}
                                            onChange={(event) => setReason(event.target.value)}
                                        />
                                        <button type="button" disabled={busy} onClick={() => send(sip.id)}>
                                            {skiT(lang, "yellowSend")}
                                        </button>
                                    </span>
                                ) : (
                                    <button type="button" className="ski-card-btn" onClick={() => { setDraftId(sip.id); setReason(""); }}>
                                        {skiT(lang, "yellowCard")}
                                    </button>
                                )
                            )}
                            {open && !mine && !card.voted && onAck && (
                                <button type="button" className="ski-card-btn" disabled={busy} onClick={() => ack(card.id)}>
                                    {skiT(lang, "yellowAck")}
                                </button>
                            )}
                            {open && card.voted && <span className="ski-meta">{skiT(lang, "yellowAcked")}</span>}
                        </li>
                    );
                })}
            </ul>
        </section>
    );
}

export function ApresBoard({skiweek, lang = "en", viewerId, onUpload, onAdd, onUndo, onRaiseCard, onAckCard, onShareMeter, now = null}) {
    const [scope, setScope] = useState("day");
    const [pill, setPill] = useState("sambuca");
    const listed = scope === "week" ? skiweek?.board?.week : skiweek?.board?.day;
    const rows = Array.isArray(listed) ? listed : [];
    return (
        <section className="skiweek skiweek-board" aria-label="Après board">
            <div className="ski-hero-top">
                <p className="ski-kicker">Après · {skiweek?.resort?.name}</p>
                <div className="ski-scope">
                    <button type="button" aria-pressed={scope === "day"} onClick={() => setScope("day")}>{skiT(lang, "day")}</button>
                    <button type="button" aria-pressed={scope === "week"} onClick={() => setScope("week")}>{skiT(lang, "week")}</button>
                </div>
            </div>
            {(onAdd || onUndo) && (
                <SambucaCounter
                    count={skiweek?.today?.sambuca_mine || 0}
                    pointsEach={skiweek?.points_per_sambuca}
                    onAdd={onAdd}
                    onUndo={onUndo}
                    lang={lang}
                />
            )}
            <YellowSipList
                sips={skiweek?.today?.sips}
                viewerId={viewerId}
                lang={lang}
                onRaise={onRaiseCard}
                onAck={onAckCard}
            />
            <BreathMeterButton
                timeZone={skiweek?.timezone}
                now={now}
                count={skiweek?.today?.sambuca_mine || 0}
                lang={lang}
                onShare={onShareMeter}
            />
            <div className="ski-pills" role="tablist">
                {PILLS.map((item) => (
                    <button key={item.id} type="button" role="tab" aria-selected={pill === item.id}
                            data-tone={item.id === "sambuca" ? "gold" : undefined}
                            onClick={() => setPill(item.id)}>
                        {skiT(lang, item.key)}
                    </button>
                ))}
            </div>
            <ol className="ski-board">
                {rows.length === 0 && <li className="ski-meta">{skiT(lang, "emptyBoard")}</li>}
                {rows.map((row, index) => (
                    <Isolate key={row?.user_id ?? index} fallback={<li className="ski-meta">—</li>}>
                    <li>
                        <span>{index + 1}</span>
                        <span>{row.username}</span>
                        <strong>{pillValue(row, pill)}</strong>
                    </li>
                    </Isolate>
                ))}
            </ol>
            <SkiPhotoStudio skiweek={skiweek} lang={lang} onUpload={onUpload}/>
        </section>
    );
}

function shareCard(title, text) {
    if (navigator.share) {
        navigator.share({title, text}).catch((err) => {
            if (err?.name === "AbortError") return;
            navigator.clipboard?.writeText(text).catch(() => {});
        });
        return;
    }
    navigator.clipboard?.writeText(text).catch(() => {});
}

function photoStatusLine(card, lang) {
    if (!card) return "";
    if (card.edit === "pending") {
        if (card.kind === "split") return skiT(lang, "photoEditingSplit");
        if (card.kind === "coronation") return skiT(lang, "photoEditingCrown");
        return skiT(lang, "photoEditingHut");
    }
    if (card.edit === "ready") return skiT(lang, "photoDone");
    if (card.fallback || card.edit === "kept") return skiT(lang, "photoKept");
    return "";
}

async function postcardFile(card) {
    const src = await fetchProtectedImage(card.download || card.image);
    if (!src) return null;
    const blob = await (await fetch(src)).blob();
    const place = (card.place || "postcard").replace(/\s+/g, "-").toLowerCase();
    const name = `postcard-${place}-${card.resort_day || "ski"}.jpg`;
    return new File([blob], name, {type: blob.type || "image/jpeg"});
}

async function downloadPostcard(card) {
    const file = await postcardFile(card);
    if (!file) return;
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    link.click();
    URL.revokeObjectURL(url);
}

function PostcardActions({card, lang}) {
    const [open, setOpen] = useState(false);
    const [hint, setHint] = useState("");
    const [busy, setBusy] = useState(false);
    if (!card?.download || (card.kind && card.kind !== "hut")) return null;
    async function send(format) {
        if (busy) return;
        setBusy(true);
        setHint("");
        try {
            const src = await fetchProtectedImage(card.download || card.image);
            if (!src) throw new Error("no image");
            const result = await shareHutPostcard({
                imageSrc: src,
                format,
                place: card.place,
                challenge: card.challenge,
                date: card.resort_day,
                title: card.joke?.title,
                line: card.joke?.line,
                hydration: card.joke?.hydration,
            });
            setOpen(false);
            if (result === "saved") setHint(skiT(lang, "shareSavedHint"));
        } catch (err) {
            if (err?.name !== "AbortError") setHint(skiT(lang, "photoTryAgain"));
        } finally {
            setBusy(false);
        }
    }
    return (
        <div className="ski-photo-actions">
            <button type="button" onClick={() => downloadPostcard(card)}>
                <Download className="h-4 w-4"/> {skiT(lang, "downloadPostcard")}
            </button>
            <button type="button" onClick={() => setOpen(true)}>{skiT(lang, "shareInstagram")}</button>
            {open && (
                <div className="ski-ig-sheet" role="dialog" aria-label={skiT(lang, "shareInstagram")}>
                    <p className="ski-photo-note">{skiT(lang, "shareInstagramHint")}</p>
                    <button type="button" disabled={busy} onClick={() => send("story")}>{skiT(lang, "shareStory")}</button>
                    <button type="button" disabled={busy} onClick={() => send("feed")}>{skiT(lang, "shareFeed")}</button>
                    <button type="button" onClick={() => setOpen(false)}>{skiT(lang, "close")}</button>
                </div>
            )}
            {hint ? <p className="ski-photo-status" role="status">{hint}</p> : null}
        </div>
    );
}

function SkiFrame({card, lang, label, onShare, showDone = false}) {
    const {src} = useProtectedImage(card?.image || null, "card");
    if (!card) return null;
    const caption = card.kind === "hut"
        ? (card.joke?.caption || "")
        : displayCoachText(card.body);
    const status = photoStatusLine(card, lang);
    const showStatus = status && (card.edit === "pending" || card.edit === "kept" || card.fallback || showDone);
    return (
        <figure className="ski-frame">
            {src && <img src={src} alt={label}/>}
            <figcaption>
                {caption ? <p>{caption}</p> : null}
                {showStatus && <p className="ski-photo-status" role="status">{status}</p>}
                {onShare && (
                    <button type="button" className="ski-share" onClick={() => onShare(caption || label)}>
                        <Share2 className="h-4 w-4"/> {skiT(lang, "share")}
                    </button>
                )}
                <PostcardActions card={card} lang={lang}/>
            </figcaption>
        </figure>
    );
}

function PhotoPick({label, ready, onFile, icon, disabled}) {
    return (
        <label className={"ski-pick" + (ready ? " is-ready" : "")} aria-disabled={disabled || undefined}>
            {icon}
            <span>{ready ? `${label} · ${ready}` : label}</span>
            <input type="file" accept="image/*,.heic,.heif" className="sr-only" disabled={disabled}
                   aria-label={label}
                   onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file && !disabled) onFile(file);
            }}/>
        </label>
    );
}

function useLocalPreview(file) {
    const [url, setUrl] = useState("");
    useEffect(() => {
        if (!file) {
            setUrl("");
            return undefined;
        }
        const next = URL.createObjectURL(file);
        setUrl(next);
        return () => URL.revokeObjectURL(next);
    }, [file]);
    return url;
}

function previewSrc(url) {
    if (typeof url !== "string" || !url) return "";
    try {
        const parsed = new URL(url);
        if (parsed.protocol === "blob:") return parsed.href;
    } catch {
        return "";
    }
    return "";
}

function SplitPreview({slopeUrl, eveningUrl, lang}) {
    const slope = previewSrc(slopeUrl);
    const evening = previewSrc(eveningUrl);
    return (
        <div className="ski-split-preview" aria-label={skiT(lang, "splitPreview")}>
            <figure>
                {slope ? <img src={slope} alt={skiT(lang, "slopePhoto")}/> : <span>{skiT(lang, "splitWaiting")}</span>}
                <figcaption>{skiT(lang, "slopePhoto")}</figcaption>
            </figure>
            <figure>
                {evening ? <img src={evening} alt={skiT(lang, "eveningPhoto")}/> : <span>{skiT(lang, "splitWaiting")}</span>}
                <figcaption>{skiT(lang, "eveningPhoto")}</figcaption>
            </figure>
        </div>
    );
}

export function SkiPhotoStudio({skiweek, lang = "en", onUpload}) {
    const [slope, setSlope] = useState(null);
    const [evening, setEvening] = useState(null);
    const [busy, setBusy] = useState(false);
    const [step, setStep] = useState("");
    const [error, setError] = useState("");
    const pending = useRef(false);
    const cards = skiweek?.cards || {};
    const huts = Array.isArray(cards.memories) ? cards.memories : (Array.isArray(cards.huts) ? cards.huts : []);
    const slopeUrl = useLocalPreview(slope);
    const eveningUrl = useLocalPreview(evening);
    const ready = skiT(lang, "ready");
    const stepLine = step === "compressing"
        ? skiT(lang, "photoCompressing")
        : step === "uploading"
            ? skiT(lang, "photoUploading")
            : "";
    async function send(kind, files) {
        if (pending.current || !onUpload) return;
        pending.current = true;
        setBusy(true);
        setError("");
        setStep("compressing");
        try {
            await onUpload(kind, files, setStep);
            setStep("");
        } catch (err) {
            setStep("");
            setError(err?.message || skiT(lang, "photoTryAgain"));
        } finally {
            pending.current = false;
            setBusy(false);
        }
    }
    return (
        <div className="ski-photos">
            <p className="ski-kicker">{skiT(lang, "hutTitle")}</p>
            <p className="ski-photo-note">{skiT(lang, "hutHint")}</p>
            {huts.length > 0 && <p className="ski-kicker">{skiT(lang, "memories")}</p>}
            {huts.length > 0 && <p className="ski-photo-note">{skiT(lang, "memoriesHint")}</p>}
            {huts.map((card, index) => (
                <Isolate key={card?.id ?? index}>
                <SkiFrame card={card} lang={lang} label={skiT(lang, "hutTitle")}
                          showDone={index === 0 && card.edit === "ready"}/>
                </Isolate>
            ))}
            {onUpload && (
                <PhotoPick label={skiT(lang, "hutTitle")} icon={<Camera className="h-5 w-5"/>} disabled={busy}
                           onFile={(file) => send("hut", [file])}/>
            )}
            {step === "compressing" || step === "uploading" ? (
                stepLine && !slope && !evening ? <p className="ski-photo-status" role="status">{stepLine}</p> : null
            ) : null}
            {error && !slope ? <p className="ski-photo-error" role="alert">{error}</p> : null}
            <p className="ski-kicker">{skiT(lang, "splitTitle")}</p>
            <p className="ski-photo-note">{skiT(lang, "splitHint")}</p>
            <Isolate>
            <SkiFrame card={cards.split} lang={lang} label={skiT(lang, "splitTitle")}
                      showDone={cards.split?.edit === "ready"}
                      onShare={(text) => shareCard(skiT(lang, "splitTitle"), text)}/>
            </Isolate>
            {onUpload && (
                <div className="ski-split-steps">
                    <div>
                        <p className="ski-photo-note">{skiT(lang, "slopeWhen")}</p>
                        <PhotoPick label={skiT(lang, "slopePhoto")} ready={slope ? ready : ""} icon={<ImageIcon className="h-5 w-5"/>}
                                   disabled={busy}
                                   onFile={(file) => {
                                       setSlope(file);
                                       if (evening) send("split", [file, evening]);
                                   }}/>
                    </div>
                    <div>
                        <p className="ski-photo-note">{skiT(lang, "eveningWhen")}</p>
                        <PhotoPick label={skiT(lang, "eveningPhoto")} ready={evening ? ready : ""} icon={<ImageIcon className="h-5 w-5"/>}
                                   disabled={busy}
                                   onFile={(file) => {
                                       setEvening(file);
                                       if (slope) send("split", [slope, file]);
                                   }}/>
                    </div>
                </div>
            )}
            {(slope || evening) && (
                <>
                    <SplitPreview slopeUrl={slopeUrl} eveningUrl={eveningUrl} lang={lang}/>
                    <p className="ski-photo-note">{skiT(lang, "splitPreviewNote")}</p>
                    {slope && !evening ? <p className="ski-photo-status" role="status">{skiT(lang, "splitProgressSlope")}</p> : null}
                    {evening && !slope ? <p className="ski-photo-status" role="status">{skiT(lang, "splitProgressEvening")}</p> : null}
                </>
            )}
            {(step === "compressing" || step === "uploading") && (slope || evening) ? (
                <p className="ski-photo-status" role="status">{stepLine}</p>
            ) : null}
            {error && (slope || evening) ? <p className="ski-photo-error" role="alert">{error}</p> : null}
        </div>
    );
}

export function SambucaSheet({skiweek, busy, onClose, onAdd, onUndo, lang = "en"}) {
    const mine = skiweek?.today?.sambuca_mine || 0;
    const logs = (skiweek?.today?.logs || []).filter((row) => row.kind === "sambuca");
    return (
        <div className="ski-sheet-back" role="presentation" onClick={onClose}>
            <section className="skiweek ski-sheet" role="dialog" aria-label="Sambuca" onClick={(event) => event.stopPropagation()}>
                <div className="ski-hero-top">
                    <p className="ski-kicker">{skiT(lang, "sambuca")}</p>
                    <button type="button" className="ski-share" onClick={onClose} aria-label={skiT(lang, "close")}>
                        <X className="h-4 w-4"/>
                    </button>
                </div>
                <p className="ski-num ski-sheet-num">{mine}</p>
                <div className="ski-stepper">
                    <button type="button" className="ski-share" aria-label={skiT(lang, "undo")} disabled={busy || logs.length === 0} onClick={onUndo}>
                        <Minus className="h-4 w-4"/>
                    </button>
                    <button type="button" className="ski-share" aria-label={skiT(lang, "addOne")} disabled={busy} onClick={() => onAdd(1)}>
                        <Plus className="h-4 w-4"/>
                    </button>
                </div>
                <div className="ski-quick">
                    {[1, 2, 3].map((amount) => (
                        <button key={amount} type="button" disabled={busy} onClick={() => onAdd(amount)}>+{amount}</button>
                    ))}
                </div>
                <ul className="ski-logs">
                    {logs.map((row) => (
                        <li key={row.id}><span>+{row.amount}</span><span>{row.logged_at ? clockHHMM(row.logged_at, skiweek?.timezone || getSiteTimeZone()) : ""}</span></li>
                    ))}
                </ul>
            </section>
        </div>
    );
}

export function ChampReveal({skiweek, onClose, onSelfie, lang = "en"}) {
    const [step, setStep] = useState("");
    const [error, setError] = useState("");
    const stepLine = step === "compressing"
        ? skiT(lang, "photoCompressing")
        : step === "uploading"
            ? skiT(lang, "photoUploading")
            : "";
    async function sendSelfie(file) {
        if (!onSelfie) return;
        setError("");
        setStep("compressing");
        try {
            await onSelfie(file, setStep);
            setStep("");
        } catch (err) {
            setStep("");
            setError(err?.message || skiT(lang, "photoTryAgain"));
        }
    }
    const crown = skiweek?.yesterday || (skiweek?.wearing?.length ? {
        users: skiweek.wearing,
        count: skiweek.wearing[0]?.count,
        resort_day: skiweek.wearing[0]?.resort_day,
        tied: skiweek.wearing.length > 1,
    } : null);
    if (!crown) return null;
    const names = (crown.users || []).map((user) => user.username).filter(Boolean);
    const joined = skiLocale(lang) === "de" ? names.join(" und ") : names.join(" and ");
    const line = names.length
        ? skiT(lang, names.length > 1 ? "shareCrown" : "wearsCrown", {names: joined, count: crown.count || 0})
        : skiT(lang, "crownOpen");
    const dayIndex = champDayIndex(skiweek, crown.resort_day);
    const title = dayIndex
        ? `${skiT(lang, "champTitle")} · ${skiT(lang, "dayN", {n: dayIndex})}`
        : skiT(lang, "champTitle");
    return (
        <div className="ski-sheet-back" role="presentation">
            <section className="skiweek ski-champ" role="dialog" aria-label={title}>
                <p className="ski-kicker">{skiweek?.resort?.name}</p>
                <h2 className="ski-open ski-crown-title">{title}</h2>
                <p>{line}</p>
                <p className="ski-photo-note">{skiT(lang, "crownHint")}</p>
                <Isolate>
                <SkiFrame card={skiweek?.cards?.coronation} lang={lang} label={skiT(lang, "coronation")} showDone/>
                </Isolate>
                {stepLine ? <p className="ski-photo-status" role="status">{stepLine}</p> : null}
                {error ? <p className="ski-photo-error" role="alert">{error}</p> : null}
                {onSelfie && (
                    <PhotoPick label={skiT(lang, "selfie")} icon={<Camera className="h-5 w-5"/>} onFile={sendSelfie}/>
                )}
                <button type="button" className="ski-share" onClick={() => shareCard(title, `${skiweek?.resort?.name || ""}: ${line}`)}>
                    <Share2 className="h-4 w-4"/> {skiT(lang, "share")}
                </button>
                <button type="button" className="ski-share" onClick={onClose}>{skiT(lang, "close")}</button>
            </section>
        </div>
    );
}

function champDayIndex(skiweek, iso) {
    const start = skiweek?.starts_at?.slice(0, 10);
    if (!start || !iso) return null;
    const ms = Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${start}T00:00:00Z`);
    if (!Number.isFinite(ms)) return null;
    return Math.round(ms / 86400000) + 1;
}

export function crownShareLine(skiweek) {
    return shareText(skiweek);
}

export function SkiFinale({skiweek, lang = "en"}) {
    const awards = skiweek?.awards || [];
    const royalty = awards.filter((row) => row.kind === "sambuca_royalty");
    const rest = awards.filter((row) => row.kind !== "sambuca_royalty");
    return (
        <section className="skiweek skiweek-hero" aria-label={skiT(lang, "finale")}>
            <p className="ski-kicker">{skiweek?.resort?.name}</p>
            <h2 className="ski-open">{skiT(lang, "finale")}</h2>
            <ol className="ski-board">
                {royalty.map((row, index) => (
                    <li key={`royalty-${row.user_id}`}>
                        <span>{index + 1}</span>
                        <span>{row.username}</span>
                        <strong>{skiT(lang, "sambuca_royalty")} · {Math.round(row.value)}</strong>
                    </li>
                ))}
            </ol>
            <p className="ski-kicker">{skiT(lang, "awards")}</p>
            <ul className="ski-board">
                {rest.map((row) => (
                    <li key={`${row.kind}-${row.user_id}`}>
                        <span>{skiT(lang, row.kind)}</span>
                        <span>{row.username}</span>
                        <strong>{row.detail}</strong>
                    </li>
                ))}
            </ul>
        </section>
    );
}
