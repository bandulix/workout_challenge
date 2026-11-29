import {useEffect, useRef, useState} from "react";
import {skiT} from "../utils/skiI18n";
import {listenForBlow} from "../utils/blowListen";
import {
    hashSeed,
    meterIsOpen,
    meterReading,
    nextHoldProgress,
    nextMicProgress,
    verdictKey,
} from "../utils/breathMeter";

const ANALYZE_MS = 900;
const RING_R = 52;
const RING_C = 2 * Math.PI * RING_R;

const VERDICT_I18N = {
    trace: "meterTrace",
    hut: "meterHut",
    apres: "meterApres",
    crown: "meterCrown",
    legend: "meterLegend",
};

function Disclaimer({lang}) {
    return <p className="ski-meter-disclaimer">{skiT(lang, "meterDisclaimer")}</p>;
}

function BlowRing({progress}) {
    const offset = RING_C * (1 - Math.max(0, Math.min(1, progress)));
    return (
        <svg className="ski-blow-ring" viewBox="0 0 120 120" aria-hidden="true">
            <circle className="ski-blow-track" cx="60" cy="60" r={RING_R}/>
            <circle className="ski-blow-fill" cx="60" cy="60" r={RING_R}
                    strokeDasharray={RING_C} strokeDashoffset={offset}/>
        </svg>
    );
}

function Gauge({reading}) {
    const t = Math.max(0, Math.min(1, Number(reading) / 2));
    const angle = -90 + t * 180;
    return (
        <svg className="ski-gauge" viewBox="0 0 200 120" aria-hidden="true">
            <path className="ski-gauge-track" d="M20 100 A80 80 0 0 1 180 100"/>
            <path className="ski-gauge-hot" d="M100 100 A80 80 0 0 1 180 100"/>
            <line className="ski-gauge-needle" x1="100" y1="100" x2="100" y2="32"
                  transform={`rotate(${angle} 100 100)`}/>
            <circle cx="100" cy="100" r="5" className="ski-gauge-hub"/>
        </svg>
    );
}

export function BreathMeterSheet({
    count = 0,
    lang = "en",
    onClose,
    onShare,
    listen = listenForBlow,
    preview = null,
}) {
    const [stage, setStage] = useState(preview || "blow");
    const [progress, setProgress] = useState(preview === "analyze" || preview === "result" ? 1 : 0);
    const [hold, setHold] = useState(preview === "blow");
    const [step, setStep] = useState(0);
    const [reading, setReading] = useState(() => meterReading(count, hashSeed(`preview-${count}`)));
    const [shared, setShared] = useState(false);
    const [shareError, setShareError] = useState("");
    const holding = useRef(false);
    const level = useRef(0);
    const usingHold = useRef(preview === "blow");
    const finished = useRef(preview === "analyze" || preview === "result");

    useEffect(() => {
        if (preview) return undefined;
        const abort = new AbortController();
        let stop = null;
        let raf = 0;
        let last = performance.now();
        let local = 0;
        let cancelled = false;
        listen({
            onLevel: (rms) => { level.current = rms; },
            signal: abort.signal,
        }).then((fn) => {
            stop = fn;
            if (cancelled) fn();
        }).catch(() => {
            if (cancelled) return;
            usingHold.current = true;
            setHold(true);
        });
        const frame = (now) => {
            const dt = Math.min(0.05, (now - last) / 1000);
            last = now;
            if (!finished.current) {
                local = usingHold.current
                    ? nextHoldProgress(holding.current ? local : 0, holding.current, dt)
                    : nextMicProgress(local, level.current, dt);
                setProgress(local);
                if (local >= 1) {
                    finished.current = true;
                    setReading(meterReading(count, hashSeed(`${count}:${Date.now()}`)));
                    setStage("analyze");
                    stop?.();
                }
            }
            raf = requestAnimationFrame(frame);
        };
        raf = requestAnimationFrame(frame);
        return () => {
            cancelled = true;
            abort.abort();
            cancelAnimationFrame(raf);
            stop?.();
        };
    }, [count, listen, preview]);

    useEffect(() => {
        if (stage !== "analyze" || preview === "result") return undefined;
        if (step >= 2) {
            const timer = setTimeout(() => setStage("result"), ANALYZE_MS);
            return () => clearTimeout(timer);
        }
        const timer = setTimeout(() => setStep((n) => n + 1), ANALYZE_MS);
        return () => clearTimeout(timer);
    }, [stage, step, preview]);

    function onHoldDown(event) {
        event.preventDefault();
        holding.current = true;
        try { event.currentTarget.setPointerCapture(event.pointerId); } catch { /* desktop click still works */ }
    }
    function onHoldUp() {
        holding.current = false;
        if (!finished.current) setProgress(0);
    }

    async function share() {
        if (!onShare || shared) return;
        setShareError("");
        try {
            await onShare({reading, verdict: verdictKey(reading), lang});
            setShared(true);
        } catch {
            setShareError(skiT(lang, "meterShareFailed"));
        }
    }

    const steps = ["meterCalibrate", "meterWarm", "meterRead"];
    const key = verdictKey(reading);
    return (
        <div className="ski-sheet-back" role="presentation" onClick={onClose}>
            <section className="skiweek ski-sheet ski-meter" role="dialog" aria-label={skiT(lang, "meterLaunch")}
                     onClick={(event) => event.stopPropagation()} data-stage={stage}>
                <p className="ski-kicker">{skiT(lang, "meterLaunch")}</p>
                {stage === "blow" && (
                    <div className="ski-meter-blow">
                        <BlowRing progress={progress}/>
                        <p className="ski-meter-title">{skiT(lang, hold ? "meterHold" : "meterBlow")}</p>
                        <p className="ski-meta">{skiT(lang, hold ? "meterHoldHint" : "meterBlowHint")}</p>
                        {hold && (
                            <button
                                type="button"
                                className="ski-meter-hold"
                                onPointerDown={onHoldDown}
                                onPointerUp={onHoldUp}
                                onPointerCancel={onHoldUp}
                                onPointerLeave={onHoldUp}
                            >
                                {skiT(lang, "meterHold")}
                            </button>
                        )}
                    </div>
                )}
                {stage === "analyze" && (
                    <div className="ski-meter-analyze">
                        <Gauge reading={0.4 + step * 0.45}/>
                        <p className="ski-meter-title" role="status">{skiT(lang, steps[step] || steps[2])}</p>
                    </div>
                )}
                {stage === "result" && (
                    <div className="ski-meter-result">
                        <Gauge reading={reading}/>
                        <p className="ski-meter-value">{reading.toFixed(2)}‰</p>
                        <p className="ski-meter-verdict">{skiT(lang, VERDICT_I18N[key])}</p>
                        {onShare && (
                            <button type="button" className="ski-meter-share" onClick={share} disabled={shared}>
                                {skiT(lang, shared ? "meterShared" : "meterShare")}
                            </button>
                        )}
                        {shareError ? <p className="ski-meta" role="alert">{shareError}</p> : null}
                    </div>
                )}
                <Disclaimer lang={lang}/>
                <button type="button" className="ski-share" onClick={onClose}>{skiT(lang, "meterClose")}</button>
            </section>
        </div>
    );
}

export function BreathMeterButton({
    timeZone = "Europe/Zurich",
    now = null,
    count = 0,
    lang = "en",
    onShare,
    listen,
}) {
    const [open, setOpen] = useState(false);
    const clock = now || new Date();
    if (!meterIsOpen(clock, timeZone)) return null;
    return (
        <>
            <button type="button" className="ski-meter-launch" onClick={() => setOpen(true)}>
                {skiT(lang, "meterLaunch")}
            </button>
            {open && (
                <BreathMeterSheet
                    count={count}
                    lang={lang}
                    onClose={() => setOpen(false)}
                    onShare={onShare}
                    listen={listen}
                />
            )}
        </>
    );
}
