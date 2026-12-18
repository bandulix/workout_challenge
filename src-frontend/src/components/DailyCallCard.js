import React, {useMemo, useState} from "react";
import {Link} from "react-router-dom";
import {ChevronRight, Moon, Play, RotateCcw, Sparkles} from "lucide-react";
import {BAND_LABEL, bandEdge} from "../utils/readinessTheme";
import {paneCardClass} from "./uiBits";

const REST_DAY_PREFIX = "wc_rest_day_v1";

function localDateKey(now = new Date()) {
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
}

function restDayStorageKey(userId, now = new Date()) {
    return `${REST_DAY_PREFIX}:${userId || "anon"}:${localDateKey(now)}`;
}

export function isRestDayLogged(userId, now = new Date()) {
    try {
        return window.localStorage.getItem(restDayStorageKey(userId, now)) === "1";
    } catch {
        return false;
    }
}

export function setRestDayLogged(userId, active, now = new Date()) {
    try {
        const key = restDayStorageKey(userId, now);
        if (active) window.localStorage.setItem(key, "1");
        else window.localStorage.removeItem(key);
    } catch {
        /* private mode */
    }
}

/**
 * Derive a truthful, non-shaming daily call by fusing:
 *  - readiness band (server band if available, otherwise derived from 7-day cadence & load)
 *  - expedition / challenge pace
 *  - closest rival or personal target
 *  - comeback own-pace context and active 48h Squad Boost
 */
export function buildDailyCall({
    readiness = null,
    workouts = [],
    workoutSummary = null,
    rivalModel = null,
    expedition = null,
    comeback = null,
    squadBoost = null,
} = {}) {
    const nonSteps = (workouts || []).filter((w) => w.sport_type !== "Steps");
    const todayMinutes = Math.round(
        nonSteps
            .filter((w) => w.start_datetime_fmt?.days_ago === 0)
            .reduce((sum, w) => sum + (Number(w.duration_seconds) || 0), 0) / 60,
    );
    const activeDays7 = Number(workoutSummary?.d7?.active_days ?? workoutSummary?.week?.days?.length ?? 0);
    const weekMinutes = Math.round(Number(workoutSummary?.week?.seconds ?? workoutSummary?.d7?.seconds ?? 0) / 60);

    // 1. Resolve readiness band: honor explicit readiness.band when present;
    //    otherwise infer sensibly from recent 7-day load & comeback state.
    let band = readiness?.band || null;
    if (!band) {
        if (activeDays7 >= 6 || weekMinutes >= 300) {
            band = "red";
        } else if (comeback?.prompt_visible || todayMinutes >= 30 || activeDays7 >= 4) {
            band = "amber";
        } else {
            band = "green";
        }
    }

    const pillLabel = band === "green" ? "Primed" : band === "red" ? "Recover" : "Steady";
    const bandColor = bandEdge(band) || "var(--good)";

    // 2. Context chips (compact, scannable, max 3)
    const chips = [];
    if (rivalModel?.kind === "chasing" && rivalModel.rivalUsername) {
        const gapTxt = Number.isFinite(Number(rivalModel.pointsGap)) && Number(rivalModel.pointsGap) > 0
            ? `${Math.round(Number(rivalModel.pointsGap))}P to @${rivalModel.rivalUsername}`
            : `${rivalModel.rivalPlacesAhead} ${rivalModel.rivalPlacesAhead === 1 ? "place" : "places"} to @${rivalModel.rivalUsername}`;
        chips.push({id: "rival", label: gapTxt});
    } else if (rivalModel?.kind === "defending" && rivalModel.rivalUsername) {
        chips.push({id: "rival", label: `Ahead of @${rivalModel.rivalUsername}`});
    } else if (rivalModel?.kind === "tied" && rivalModel.rivalUsername) {
        chips.push({id: "rival", label: `Level with @${rivalModel.rivalUsername}`});
    } else if (rivalModel?.kind === "personal-goal" && rivalModel.goalTarget != null) {
        const left = rivalModel.goalCompleted
            ? `Weekly ${rivalModel.goalLabel} goal hit`
            : rivalModel.goalRemaining != null
                ? `${rivalModel.goalRemaining} ${rivalModel.goalLabel} left this week`
                : `Target: ${rivalModel.goalTarget} ${rivalModel.goalLabel}`;
        chips.push({id: "goal", label: left});
    }

    const pace = Number(expedition?.pace_percent);
    const progress = Number(expedition?.progress_percent);
    const behindPace = Boolean(expedition?.enabled && Number.isFinite(pace) && Number.isFinite(progress) && pace - progress >= 2);
    if (expedition?.enabled && Number.isFinite(progress)) {
        if (behindPace) {
            chips.push({id: "trail", label: `Trail ${Math.round(progress)}% · ${Math.round(pace - progress)}% behind pace`});
        } else {
            chips.push({id: "trail", label: `Trail ${Math.round(progress)}% complete`});
        }
    }

    const needsBoost = Boolean(squadBoost && !squadBoost.unlocked && !squadBoost.user_completed);
    if (needsBoost) {
        chips.push({
            id: "boost",
            label: `Squad Boost: ${squadBoost.completed_count}/${squadBoost.target_members} crew`,
        });
    }

    // 3. Synthesize ONE concrete, right-sized recommendation
    let headline;
    let detail;
    let recommendRest = false;

    if (todayMinutes > 0 && band !== "red") {
        headline = `You already banked ${todayMinutes} min today`;
        detail = needsBoost && todayMinutes < (squadBoost?.min_minutes || 20)
            ? `One ${squadBoost.min_minutes}-min session locks in your spot on the 48h Squad Boost.`
            : "Today's box is ticked. Extra work is optional — recover well or log a bonus session.";
    } else if (band === "red") {
        recommendRest = true;
        headline = "Day to rest and recover";
        detail = activeDays7 >= 5
            ? `You've logged ${activeDays7} active days this week. Take a recovery day — or keep it to a gentle 15-min walk.`
            : (readiness?.why || "Energy is low today. Rest counts as smart training.");
    } else if (comeback?.prompt_visible) {
        const mins = needsBoost ? Math.max(20, squadBoost.min_minutes || 20) : 20;
        headline = `Ease back in with ${mins} min at your own pace`;
        detail = comeback.return_action
            || "A short, comfortable session rebuilds your rhythm — zero pressure.";
    } else if (needsBoost) {
        const mins = squadBoost.min_minutes || 20;
        headline = `Log a ${mins}+ min session to power the Squad Boost`;
        detail = rivalModel?.kind === "chasing" && rivalModel.rivalUsername
            ? `Helps unlock the crew boost and narrows the gap to @${rivalModel.rivalUsername}.`
            : `${squadBoost.remaining_members} more crew ${squadBoost.remaining_members === 1 ? "session" : "sessions"} needed inside 48h.`;
    } else if (rivalModel?.kind === "chasing" && rivalModel.rivalUsername) {
        const duration = band === "green" ? 30 : 20;
        headline = `Log a ${duration}-min ${band === "green" ? "steady push" : "easy session"} toward @${rivalModel.rivalUsername}`;
        detail = behindPace
            ? `Moves you closer on the board and pulls the crew toward today's ${Math.round(pace)}% trail pace.`
            : (rivalModel.suggestedWorkout
                ? `If it fits your day, ${rivalModel.suggestedWorkout} builds momentum.`
                : "Your next planned session keeps the pressure on.");
    } else if (behindPace) {
        const duration = band === "green" ? 30 : 20;
        headline = `Log ${duration} min to pull the crew back on trail pace`;
        detail = `Crew is at ${Math.round(progress)}% vs ${Math.round(pace)}% target pace on ${expedition.route_title || "the trail"}.`;
    } else if (rivalModel?.kind === "personal-goal" && !rivalModel.goalCompleted) {
        headline = rivalModel.suggestedWorkout
            ? `Aim for ${rivalModel.suggestedWorkout}`
            : `Keep chipping away at your weekly ${rivalModel.goalLabel} target`;
        detail = "Steady sessions add up faster than heroic ones.";
    } else {
        const duration = band === "green" ? 30 : 20;
        headline = `Log a ${duration}-min session to keep your week rolling`;
        detail = weekMinutes > 0
            ? `You're at ${weekMinutes} min this week — right on rhythm.`
            : "Start the week with any movement that feels good.";
    }

    return {
        band,
        bandLabel: BAND_LABEL[band] || pillLabel,
        pillLabel,
        bandColor,
        headline,
        detail,
        chips: chips.slice(0, 3),
        recommendRest,
        todayMinutes,
        challengeId: rivalModel?.challengeId || expedition?.competition_id || null,
        challengeName: rivalModel?.challengeName || expedition?.title || null,
    };
}

export default function DailyCallCard({
    userId = null,
    readiness = null,
    workouts = [],
    workoutSummary = null,
    rivalModel = null,
    expedition = null,
    comeback = null,
    squadBoost = null,
    onLogSession,
}) {
    const [restLogged, setRestLogged] = useState(() => isRestDayLogged(userId));
    const call = useMemo(
        () => buildDailyCall({readiness, workouts, workoutSummary, rivalModel, expedition, comeback, squadBoost}),
        [readiness, workouts, workoutSummary, rivalModel, expedition, comeback, squadBoost],
    );

    const triggerLog = onLogSession || (() => window.dispatchEvent(new Event("wc:open-log")));

    function toggleRest(next) {
        setRestDayLogged(userId, next);
        setRestLogged(next);
    }

    return (
        <section
            aria-label="The Daily Call"
            className={"mb-4 " + paneCardClass}
            style={{
                borderColor: restLogged ? "var(--hairline)" : "rgba(215, 255, 62, 0.45)",
                borderLeftWidth: 4,
                borderLeftColor: restLogged ? "var(--good)" : call.bandColor,
            }}
        >
            <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="t-label flex items-center gap-1.5 text-muted">
                    <Sparkles className="h-3.5 w-3.5 text-volt-400" aria-hidden="true"/>
                    The Daily Call
                    {call.challengeName ? (
                        <span className="font-semibold normal-case tracking-normal text-muted">· {call.challengeName}</span>
                    ) : null}
                </p>
                <span
                    className="t-label rounded-full px-2.5 py-0.5"
                    style={{
                        color: restLogged ? "var(--good)" : call.bandColor,
                        border: `1px solid ${restLogged ? "var(--good)" : call.bandColor}`,
                    }}
                >
                    {restLogged ? "Rest day" : call.pillLabel}
                </span>
            </div>

            {restLogged ? (
                <>
                    <h2 className="mt-2 text-lg font-extrabold leading-snug text-white">
                        Rest day locked in — recovery counts
                    </h2>
                    <p className="mt-1 text-sm text-muted">
                        Take it easy today. Stretch, walk, or switch off — you can still log a session anytime if you change your mind.
                    </p>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                        <button
                            type="button"
                            onClick={() => toggleRest(false)}
                            className="inline-flex min-h-[44px] items-center gap-1.5 btn-ghost px-4 py-2 text-xs font-bold"
                        >
                            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true"/>
                            Undo rest day
                        </button>
                        <button
                            type="button"
                            onClick={triggerLog}
                            className="inline-flex min-h-[44px] items-center gap-1.5 btn-plate-ink px-4 py-2 text-xs font-bold"
                        >
                            Log Session anyway
                        </button>
                    </div>
                </>
            ) : (
                <>
                    <h2 className="mt-2 text-lg font-extrabold leading-snug text-white">
                        {call.headline}
                    </h2>
                    <p className="mt-1 text-sm leading-relaxed text-muted">
                        {call.detail}
                    </p>

                    {call.chips.length > 0 && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {call.chips.map((chip) => (
                                <span
                                    key={chip.id}
                                    className="inline-flex items-center rounded-full border border-white/10 bg-[var(--surface-2)] px-2.5 py-1 text-xs font-semibold text-white/85 tabular-nums"
                                >
                                    {chip.label}
                                </span>
                            ))}
                        </div>
                    )}

                    <div className="mt-3.5 flex flex-wrap items-center gap-2">
                        {call.recommendRest ? (
                            <>
                                <button
                                    type="button"
                                    onClick={() => toggleRest(true)}
                                    className="inline-flex min-h-[44px] items-center gap-1.5 btn-plate px-4 py-2 text-xs font-bold"
                                >
                                    <Moon className="h-3.5 w-3.5" aria-hidden="true"/>
                                    Take Rest Day
                                </button>
                                <button
                                    type="button"
                                    onClick={triggerLog}
                                    className="inline-flex min-h-[44px] items-center gap-1.5 btn-ghost px-4 py-2 text-xs font-bold"
                                >
                                    <Play className="h-3.5 w-3.5" aria-hidden="true"/>
                                    Log Session
                                </button>
                            </>
                        ) : (
                            <>
                                <button
                                    type="button"
                                    onClick={triggerLog}
                                    className="inline-flex min-h-[44px] items-center gap-1.5 btn-plate px-4 py-2 text-xs font-bold"
                                >
                                    <Play className="h-3.5 w-3.5" aria-hidden="true"/>
                                    Log Session
                                </button>
                                <button
                                    type="button"
                                    onClick={() => toggleRest(true)}
                                    className="inline-flex min-h-[44px] items-center gap-1.5 btn-ghost px-4 py-2 text-xs font-bold"
                                >
                                    <Moon className="h-3.5 w-3.5" aria-hidden="true"/>
                                    Take Rest Day
                                </button>
                            </>
                        )}
                        {call.challengeId && (
                            <Link
                                to={`/competition/${call.challengeId}`}
                                className="ml-auto inline-flex min-h-[44px] items-center gap-1 px-2 text-xs font-bold text-muted hover:text-white"
                            >
                                Challenge <ChevronRight className="h-4 w-4" aria-hidden="true"/>
                            </Link>
                        )}
                    </div>
                </>
            )}
        </section>
    );
}
