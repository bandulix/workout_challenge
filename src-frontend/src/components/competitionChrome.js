import React, {useEffect, useState} from "react";
import {useNavigate, useSearchParams} from "react-router-dom";
import {useDispatch} from "react-redux";
import {Megaphone, Share2, SlidersHorizontal, Timer, UserRoundPlus} from "lucide-react";
import {competitionsApi} from "../utils/reducers/competitionsSlice";
import {useLeaveCompetitionMutation} from "../utils/reducers/joinSlice";
import {messageResults, useGetDrillConfigsQuery, useGetDrillMessageByIdQuery, useGetDrillMessagesQuery, useGetWorkoutCoachMessageQuery, useLazyGetDrillMessagesQuery} from "../utils/reducers/drillInstructorSlice";
import CompetitionForm from "../forms/competitionForm";
import CompetitionInviteModal from "../forms/shareModal";
import TransferOwnershipForm from "../forms/transferOwnershipForm";
import DrillInstructorConfigForm from "../forms/drillInstructorConfigForm";
import ActivityGoalsForm from "../forms/activityGoalsForm";
import {sportLabelShort} from "../utils/sports";
import {calendarKey, daysBetweenKeys, getSiteTimeZone} from "../utils/siteTime";
import {feedKindLabel} from "../utils/feedKindLabel";
import {EmptyState, PaneHead, paneCardClass} from "./uiBits";
import {MissingCard} from "./designBits";
import {useGetUserByIdQuery} from "../utils/reducers/usersSlice";
import {topSportCounts} from "../utils/sportCounts";
import CoachThread from "./CoachThread";
import PhotoPost from "./PhotoPost";
import {ActivityReactProvider, ActivityStampButton, ActivityStampIcons} from "./ActivityReacts";
import {CoachHandover} from "./CoachVoteBox";
import PersonaAvatar from "./PersonaAvatar";
import ProfileAvatar from "./ProfileAvatar";
import {OrderRibbon, RoastGallery, coachAccentStyle, accentHex} from "./gameBits";
import {OverlaySheet} from "../forms/basicComponents";
import ShareMomentModal from "./ShareMomentModal";
import {elapsedSince, timeAgo} from "../utils/time";
import {useProtectedImage} from "../utils/protectedMedia";
import usePollingInterval from "../utils/usePollingInterval";
import {confirmAction} from "../utils/dialogs";
import {toast} from "../utils/toasts";
import {feedSfxItems, useSfxObserver} from "../utils/sfx";
import {pageResults, scoreGoals} from "../utils/queryPage";
import {challengeDaysLeftLabel, challengeEndChip} from "../utils/challenge";
import {displayCoachText} from "../utils/coachText";
import {Isolate} from "../utils/miscellaneous";

export function HeaderIconButton({onClick, title, icon: Icon, danger = false, isLoading = false}) {
    return (
        <button onClick={onClick} title={title} aria-label={title} disabled={isLoading}
                className={"p-2 rounded-full min-h-[40px] min-w-[40px] flex items-center justify-center transition active:scale-95 " +
                    (danger ? "text-gray-400 hover:text-red-500 hover:bg-red-500/10"
                            : "text-gray-400 hover:text-ink-950 dark:hover:text-white hover:bg-ink-950/[0.05] dark:hover:bg-white/[0.06]")}>
            <Icon className={"h-5 w-5 " + (isLoading ? "animate-pulse" : "")}/>
        </button>
    );
}

export function CompetitionHead({competition, feed, isOwner, goals, user, archiveSlotRef, language}) {

    const [showEditCompetitionModal, setShowEditCompetitionModal] = useState(false);
    const [showInviteCompetitionModal, setShowInviteCompetitionModal] = useState(false);
    const [showTransferCompetitionModal, setShowTransferCompetitionModal] = useState(false);
    const [showDrillInstructorModal, setShowDrillInstructorModal] = useState(false);
    const [showModifyGoals, setShowModifyGoals] = useState(false);
    const [goalsOpen, setGoalsOpen] = useState(false);
    const scoredGoals = React.useMemo(
        () => scoreGoals(goals, feed, user?.id, user),
        [goals, feed, user],
    );
    const {total: countTotal, groups: countGroups} = React.useMemo(() => {
        if (feed && !Array.isArray(feed) && typeof feed.workout_count === "number") {
            return {total: feed.workout_count, groups: feed.sport_groups || {}};
        }
        const list = pageResults(feed).filter((item) => item.workout !== null);
        return topSportCounts(list, "workout__sport_type");
    }, [feed]);

    const navigate = useNavigate();
    const dispatch = useDispatch();

    const [leaveCompetition, {
        isLoading: leaveIsLoading,
    }] = useLeaveCompetitionMutation();

    async function triggerLeaveCompetition() {
        const confirmation = await confirmAction('Are you sure you want to leave this challenge? Your earned points for yourself and your team will be unrecoverably deleted and you lose your spot on the leaderboard.');
        if (confirmation) {
            try {
                const data = await leaveCompetition(competition.id).unwrap();
                dispatch(competitionsApi.util.invalidateTags([{ type: 'Competition', id: competition.id }]));
                navigate('/dashboard');
            } catch (err) {
                console.error('Error leaving completion:', err);
                toast.error('Could not leave the challenge. Please try again.');
            }

        }
    }



    const endChip = challengeEndChip(competition.end_date, competition.end_date_fmt, new Date(), language);
    const daysLeftText = challengeDaysLeftLabel(competition.end_date);
    const headerStatusText = endChip?.kind === "ended"
        ? endChip.text
        : endChip?.kind === "last"
            ? endChip.text
            : daysLeftText;

    const showGoals = scoredGoals.length > 0 || isOwner;

    return (
        <div className="season-bleed mb-2 overflow-hidden pb-2 text-ink-950 dark:text-white">
            <div className="p-5 sm:p-6">
                <h1 className="font-display text-xl uppercase tracking-wide">{competition.name}</h1>
                <div className="mt-0.5 flex items-center justify-between gap-3">
                    <p className="text-xs text-muted">{competition.start_date_fmt} – {competition.end_date_fmt}</p>
                    {endChip && endChip.kind === "ended" ? (
                        <span className="shrink-0 text-xs text-muted">{headerStatusText}</span>
                    ) : headerStatusText ? (
                        <span className={"shrink-0 inline-flex items-center gap-1.5 text-xs font-extrabold tracking-wide " +
                            (endChip?.kind === "last"
                                ? "uppercase tracking-[0.12em] text-amber-700 dark:text-amber-300"
                                : "text-ink-950 dark:text-white/80")}>
                            {endChip?.kind === "last" ? <Timer className="h-3.5 w-3.5"/> : null}
                            {headerStatusText}
                        </span>
                    ) : null}
                </div>
                {/* Goals and Echo Archive share this row, directly under
                    the title. On a phone the stats row is already full, so
                    the pill cannot share it: a wrap lands on the hero.
                    This row does not wrap. */}
                <div className="flex w-full flex-nowrap items-center justify-end gap-1 has-[button]:mt-2.5">
                    <div ref={archiveSlotRef} className="flex shrink-0 items-center"/>
                    {showGoals && (
                        <button type="button" onClick={() => setGoalsOpen((v) => !v)}
                                aria-expanded={goalsOpen}
                                className={"shrink-0 rounded-full px-3.5 py-1.5 text-xs font-bold uppercase tracking-wide min-h-[44px] transition " +
                                    (goalsOpen ? "bg-volt-400 text-ink-950 shadow-glow-volt" : "btn-glass")}>
                            Goals
                        </button>
                    )}
                </div>
                <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2">
                    <div className="flex items-baseline gap-1.5 shrink-0">
                        <span className="text-2xl font-display tabular-nums text-ink-950 dark:text-white">{countTotal}</span>
                        <span className="uppercase text-xs tracking-wide text-muted">crew workouts</span>
                    </div>
                    {Object.entries(countGroups).map(([label, count], index) => (
                        <div key={"stat" + index} className="hidden lg:flex lg:flex-col lg:items-center shrink-0 px-1">
                            <span className="text-lg font-semibold leading-tight tabular-nums">{count}</span>
                            <span className="uppercase text-xs tracking-wide text-muted">{sportLabelShort(label)}</span>
                        </div>
                    ))}
                    <div className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-1">
                        {isOwner && (
                            <HeaderIconButton title="Edit challenge" icon={SlidersHorizontal} onClick={() => setShowEditCompetitionModal(competition.id)}/>
                        )}
                        {isOwner && (
                            <HeaderIconButton title="Coach settings" icon={Megaphone} onClick={() => setShowDrillInstructorModal(true)}/>
                        )}
                        <HeaderIconButton title="Invite Others" icon={UserRoundPlus} onClick={() => setShowInviteCompetitionModal(true)}/>
                    </div>
                </div>
                {!isOwner && (
                    <div className="mt-3 flex justify-end">
                        <button type="button" onClick={triggerLeaveCompetition} disabled={leaveIsLoading}
                                className="text-xs text-gray-500 dark:text-gray-400 hover:text-red-500 transition min-h-[44px] px-2">
                            Leave challenge
                        </button>
                    </div>
                )}
            </div>

            {showGoals && (
                <>
                    <div className={"grid transition-[grid-template-rows] duration-300 ease-out " +
                        (goalsOpen ? "grid-rows-[1fr]" : "grid-rows-[0fr]")}>
                        <div className="overflow-hidden">
                            <div className="px-5 sm:px-6 pb-5 pt-3">
                                <div className="flex items-center justify-between gap-2 mb-2">
                                    <p className="t-caption text-gray-400">Challenge goals</p>
                                    {isOwner && (
                                        <button type="button" onClick={() => setShowModifyGoals(true)}
                                                className="text-xs font-bold uppercase tracking-wide text-gray-400 hover:text-ink-950 dark:hover:text-white transition min-h-[44px] px-2">
                                            Edit
                                        </button>
                                    )}
                                </div>
                                {scoredGoals.length === 0 ? (
                                    <p className="text-xs text-gray-400">No challenge goals yet. Add targets so the field knows what to chase.</p>
                                ) : (
                                    <div className="space-y-2">
                                        {scoredGoals.map((goal) => {
                                            const pct = Math.min(Math.max(Number(goal.points_capped) || 0, 0), 100);
                                            const complete = pct >= 100;
                                            const empty = pct <= 0;
                                            return (
                                                <div key={goal.id} className="rounded-2xl glass-inset px-3 py-2">
                                                    <div className="flex items-baseline justify-between gap-2">
                                                        <p className="text-sm font-semibold truncate">{goal.name}</p>
                                                        <p className="text-xs text-gray-400 shrink-0">
                                                            {Math.round(goal.goal).toLocaleString()} {goal.metric} / {goal.period}
                                                        </p>
                                                    </div>
                                                    <div className="mt-1.5 flex items-center gap-2">
                                                        <div className="flex-1 h-2 rounded-full bg-ink-950/10 dark:bg-white/10 overflow-hidden"
                                                             role="progressbar" aria-valuemin={0} aria-valuemax={100}
                                                             aria-valuenow={Math.round(pct)}
                                                             aria-label={`${goal.name}: ${Math.round(pct)} of 100 points`}>
                                                            <div className={"h-full rounded-full transition-all " +
                                                                (empty ? "bg-ink-950/10 dark:bg-white/15" : complete ? "bg-volt-400" : "bg-gradient-to-r from-volt-600 to-volt-400")}
                                                                 style={{width: pct + "%"}}/>
                                                        </div>
                                                        <span className="text-xs font-extrabold text-volt-700 dark:text-volt-300 w-10 text-right">
                                                            {Math.round(pct)}P
                                                        </span>
                                                    </div>
                                                </div>
                                            );
                                        })}
                                    </div>
                                )}
                            </div>
                        </div>
                    </div>
                </>
            )}

            {(showEditCompetitionModal) && <CompetitionForm setModalState={setShowEditCompetitionModal} setShowTransferCompetitionModal={setShowTransferCompetitionModal} competition={competition}/>}
            {(showInviteCompetitionModal) && <CompetitionInviteModal setModalState={setShowInviteCompetitionModal} competition={competition}/>}
            {(showTransferCompetitionModal) && <TransferOwnershipForm setModalState={setShowTransferCompetitionModal} competition={competition}/>}
            {(showDrillInstructorModal) && <DrillInstructorConfigForm competition={competition} setModalState={setShowDrillInstructorModal}/>}
            {showModifyGoals && (
                <ActivityGoalsForm setModalState={setShowModifyGoals} competitionId={competition.id}/>
            )}

        </div>
    )
}


// Challenge feed: independent glass cards on the gym plate. One visual
// language for workouts, photos, and coach announcements. First paint
// shows the 10 newest posts; "Show more" pages back from there.
const FEED_PAGE = 10;

function dayLabel(iso) {
    if (!iso) return "";
    const zone = getSiteTimeZone();
    const thenKey = calendarKey(iso, zone);
    const nowKey = calendarKey(new Date(), zone);
    const diff = daysBetweenKeys(nowKey, thenKey);
    if (diff === 0) return "Today";
    if (diff === 1) return "Yesterday";
    return new Date(iso).toLocaleDateString(undefined, {
        weekday: "short",
        month: "short",
        day: "numeric",
        timeZone: zone,
        ...(thenKey.slice(0, 4) !== nowKey.slice(0, 4) ? {year: "numeric"} : {}),
    });
}

function groupByDay(list) {
    const groups = [];
    for (const m of list) {
        const label = dayLabel(m.posted_at);
        const last = groups[groups.length - 1];
        if (last && last.label === label) last.items.push(m);
        else groups.push({label, items: [m]});
    }
    return groups;
}

export function activityPictures(message) {
    // The athlete's upload and the coach's edited picture are both part
    // of the activity. A photo thread root carries the upload on itself;
    // a workout thread carries it as a photo reply. The edit is the
    // coach reply that has an image.
    const replies = message?.replies || [];
    const uploadReply = replies.find((r) => r.kind === "photo" && r.image && !r.is_coach) || null;
    const editReply = replies.find((r) => r.is_coach && r.image) || null;
    const upload = uploadReply?.image
        || ((message?.kind === "photo" && message.image) ? message.image : null);
    return {
        upload,
        edit: editReply?.image || null,
        uploadReply,
        editReply,
    };
}

export function displayedActivityPicture(message) {
    // The feed shows the coach's edit. The original stays the fallback
    // until that edit exists, and if the edit never arrives.
    const pics = activityPictures(message);
    if (pics.edit) return {url: pics.edit, kind: "edit", reply: pics.editReply};
    if (pics.upload) return {url: pics.upload, kind: "upload", reply: pics.uploadReply};
    return null;
}

const EDIT_WAIT_MS = 3 * 60 * 1000;

export function activityEditPending(message, now = Date.now()) {
    const pics = activityPictures(message);
    if (!pics.upload || pics.edit) return false;
    const stamp = Date.parse(pics.uploadReply?.posted_at || message?.posted_at || "");
    if (!Number.isFinite(stamp)) return false;
    return now - stamp < EDIT_WAIT_MS;
}

export function feedHasPendingEdit(messages, now = Date.now()) {
    return (messages || []).some((message) => activityEditPending(message, now));
}

export function activityBackdropUrl(message) {
    return displayedActivityPicture(message)?.url || null;
}

function threadReplies(message) {
    // Same filter as CoachThread: original photos count, coach remix does not.
    return (message.replies || []).filter((r) => !(r.is_coach && r.image));
}

function FeedCard({children}) {
    return (
        <article className={paneCardClass}>
            {children}
        </article>
    );
}

function CoachSpeech({persona, children, compact = false}) {
    if (!children) return null;
    const accentVars = coachAccentStyle(persona?.theme_color);
    return (
        <div className="flex items-start gap-2">
            {!compact && <PersonaAvatar persona={persona} size={28} glow className="mt-0.5"/>}
            <blockquote className="coach-quote coach-quote--inline relative min-w-0 flex-1 rounded-2xl px-3.5 py-2.5"
                        style={accentVars}>
                {compact && persona?.name && (
                    <p className="mb-1 text-[11px] font-bold uppercase tracking-wider" style={{color: "var(--coach-accent)"}}>
                        {persona.name}
                    </p>
                )}
                <p className="relative text-[15px] leading-relaxed break-words">{children}</p>
            </blockquote>
        </div>
    );
}

const SPARK_GLYPHS = ["⋆", "·", "✦", "∗"];

const METRIC_TEXT = {
    min: {unit: "active minutes", of: (g) => `${g} active minutes`},
    num: {unit: "activities", of: (g) => `${g} ${g === "1" ? "activity" : "activities"}`},
    kcal: {unit: "kcal", of: (g) => `${g} kcal`},
    km: {unit: "km", of: (g) => `${g} km`},
    kj: {unit: "kJ", of: (g) => `${g} kJ`},
};

const PERIOD_TEXT = {
    day: "each day",
    week: "each week",
    month: "each month",
    year: "each year",
    competition: "over the whole challenge",
};

function plainNum(n) {
    const x = Number(n);
    if (!Number.isFinite(x)) return "";
    if (Number.isInteger(x)) return String(x);
    return String(Math.round(x * 100) / 100);
}

function prettyNum(n) {
    const x = Number(n);
    if (!Number.isFinite(x)) return "";
    if (Number.isInteger(x)) return x.toLocaleString();
    return (Math.round(x * 100) / 100).toLocaleString();
}

function factorBit(row) {
    const factor = Number(row.sport_factor);
    const factorTxt = Number.isFinite(factor) ? factor.toFixed(2) : "1.00";
    const sport = sportLabelShort(row.sport);
    return `activity factor (${factorTxt} from settings, ${sport})`;
}

function metricFormula(row) {
    const g = plainNum(row.target);
    if (!g) return null;
    const factor = factorBit(row);
    switch (row.metric) {
        case "min": {
            const m = row.minutes != null ? plainNum(row.minutes) : "—";
            return `points = active minutes (${m}) ÷ ${g} × 100 × ${factor}`;
        }
        case "num":
            return `points = 1 ÷ ${g} × 100 × ${factor}`;
        case "kcal": {
            const k = row.kcal != null ? prettyNum(row.kcal) : "—";
            const ef = Number(row.effort_factor);
            const eTxt = Number.isFinite(ef) ? ef.toFixed(2) : "1.00";
            return `points = kcal (${k}) ÷ (${g} × effort factor ${eTxt}) × 100 × ${factor}`;
        }
        case "km": {
            const d = row.km != null ? prettyNum(row.km) : "—";
            const df = Number(row.distance_factor);
            const dTxt = Number.isFinite(df) ? df.toFixed(2) : "1.00";
            return `points = km (${d}) ÷ (${g} × distance factor ${dTxt}) × 100 × ${factor}`;
        }
        case "kj": {
            const k = row.kcal != null ? prettyNum(row.kcal) : "—";
            const ef = Number(row.effort_factor);
            const eTxt = Number.isFinite(ef) ? ef.toFixed(2) : "1.00";
            return `points = kcal (${k}) × 4.18 ÷ (${g} × effort factor ${eTxt}) × 100 × ${factor}`;
        }
        default:
            return null;
    }
}

function capHitLine(row) {
    const hit = row.cap_hit;
    if (!hit) return null;
    const pts = Math.round(Number(hit.points != null ? hit.points : row.points) || 0);
    const unit = METRIC_TEXT[row.metric]?.unit ?? "";
    const limit = hit.limit != null ? ` of ${prettyNum(hit.limit)} ${unit}` : "";
    if (hit.kind === "day") {
        return `Capped at ${pts}P. You hit the daily limit${limit}.`;
    }
    if (hit.kind === "week") {
        return `Capped at ${pts}P. You hit the weekly limit${limit}.`;
    }
    if (hit.kind === "workout") {
        return `Capped at ${pts}P. You hit the per-workout limit${limit}.`;
    }
    if (hit.kind === "workout_min") {
        return `Counted ${pts}P. Below the per-workout minimum${limit}.`;
    }
    return `Capped at ${pts}P. A limit was hit.`;
}

function capLines(row) {
    const unit = METRIC_TEXT[row.metric]?.unit ?? "units";
    const lines = [];
    const push = (label, min, max) => {
        const parts = [];
        if (min != null && min !== "") parts.push(`nothing counts until ${prettyNum(min)} ${unit}`);
        if (max != null && max !== "") parts.push(`at most ${prettyNum(max)} ${unit} count`);
        if (parts.length) lines.push({label, text: parts.join("; ")});
    };
    push("This workout", row.min_per_workout, row.max_per_workout);
    push("Today", row.min_per_day, row.max_per_day);
    push("This week", row.min_per_week, row.max_per_week);
    return lines;
}

function pointsRowExplain(row) {
    if (row.kind === "photo") {
        return (
            <p className="mt-1 text-[14px] leading-snug text-gray-500 dark:text-gray-400">
                Legacy photo award retained from the old scoring rules; new photos do not add points.
            </p>
        );
    }
    if (row.kind === "order") {
        const earned = Math.round(Number(row.points) || 0) > 0;
        return (
            <p className="mt-1 text-[14px] leading-snug text-gray-500 dark:text-gray-400">
                {earned ? "+5P for completing today's order. Caps do not apply." : "Complete today's order for +5P. Caps do not apply."}
            </p>
        );
    }
    if (row.kind === "award") {
        return (
            <p className="mt-1 text-[14px] leading-snug text-gray-500 dark:text-gray-400">
                Bonus on top of the goals.
            </p>
        );
    }
    const metric = METRIC_TEXT[row.metric];
    const period = PERIOD_TEXT[row.period] || row.period;
    const target = prettyNum(row.target);
    const formula = metricFormula(row);
    const hit = capHitLine(row);
    const caps = capLines(row);
    const rawPts = Math.round(Number(row.raw) || 0);
    const counted = Math.round(Number(row.points) || 0);
    return (
        <div className="mt-1 space-y-1.5 text-[14px] leading-snug text-gray-500 dark:text-gray-400">
            {metric && target ? (
                <p>
                    Goal: {metric.of(target)} {period}. 100P if you hit it.
                </p>
            ) : (
                <p>Toward the {row.label} goal.</p>
            )}
            {formula && (
                <p className="font-mono text-[13px] leading-snug text-gray-600 dark:text-gray-400 break-words">
                    {formula}
                    {row.raw != null ? ` = ${rawPts}P before limits` : ""}
                </p>
            )}
            {hit ? (
                <p className="font-semibold text-gray-700 dark:text-gray-200">{hit}</p>
            ) : counted > 0 ? (
                <p>No cap. Full {counted}P counts.</p>
            ) : (
                <p>0P this session.</p>
            )}
            {!hit && caps.length > 0 && (
                <ul className="space-y-0.5">
                    {caps.map((line) => (
                        <li key={line.label}>
                            <b className="text-gray-600 dark:text-gray-300">{line.label}:</b> {line.text}
                        </li>
                    ))}
                </ul>
            )}
            {row.count_steps_as_walks === false && (
                <p>Step totals do not count.</p>
            )}
        </div>
    );
}

export function PointsChip({capped, raw, size = "md", message = null, mine = true}) {
    const [open, setOpen] = useState(false);
    const needDetail = open && message?.id && !(message.points_breakdown || []).length;
    const {data: detail} = useGetDrillMessageByIdQuery(message?.id, {skip: !needDetail});
    if (capped == null) return null;
    const n = Math.max(0, Number(capped) || 0);
    const starred = raw != null && Number(capped) !== Number(raw);
    const t = Math.min(1, n / 100);
    const large = size === "lg";
    const cheapMotion = !mine || (typeof window !== "undefined" && (
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
        || window.matchMedia("(hover: none)").matches
    ));
    const sparkN = cheapMotion ? 0 : Math.max(1, Math.round(t * 7));
    const sparks = [];
    for (let i = 0; i < sparkN; i += 1) {
        sparks.push(
            <span
                key={i}
                className="points-spark"
                aria-hidden="true"
                style={{
                    "--sa": `${(360 / sparkN) * i}deg`,
                    "--sr": `${(large ? 20 : 16) + (i % 3) * 5 + t * 6}px`,
                    "--sd": `${2.8 - t * 1.2 + (i % 3) * 0.2}s`,
                    "--sdelay": `${-i * 0.22}s`,
                    "--ss": `${(large ? 6 : 5) + (i % 2)}px`,
                    "--hue": `${(i * 360) / sparkN}`,
                }}
            >
                <span>{SPARK_GLYPHS[i % SPARK_GLYPHS.length]}</span>
            </span>
        );
    }
    const breakdown = detail?.points_breakdown || message?.points_breakdown || [];
    const addends = breakdown.filter((row) => Math.round(Number(row.points) || 0) !== 0);
    const summary = message?.workout_summary;
    const challenge = message?.competition_name;
    return (
        <>
            <button
                type="button"
                aria-label="How these points were calculated"
                onClick={(e) => { e.stopPropagation(); setOpen(true); }}
                className="points-chip-wrap relative inline-flex shrink-0 items-center justify-center p-3 -m-3">
                {sparks}
                <span
                    className={(mine ? "points-chip-bob " : "") + "relative z-[1] inline-flex flex-col items-center gap-0.5"}
                    style={mine ? {
                        "--pg": `${12 + t * 28}px`,
                        "--pa": 0.22 + t * 0.5,
                        "--px": `${0.5 + t * 2.4}px`,
                        "--py": `${0.4 + t * 2}px`,
                        "--pr": `${0.4 + t * 2.4}deg`,
                        "--pd": `${2.6 - t * 1.15}s`,
                    } : undefined}
                >
                    <span className={"rounded-full font-extrabold whitespace-nowrap tabular-nums leading-none " +
                        (large ? "text-[15px] px-3 py-1.5 " : "text-[12px] px-2 py-0.5 ") +
                        (mine
                            ? "points-chip text-ink-950 bg-volt-400"
                            : "border border-white/10 bg-[var(--surface-2)] text-[var(--other)]")}>
                        +{Math.round(n).toLocaleString()}P{starred ? "*" : ""}
                    </span>
                </span>
            </button>
            {open && (
                <OverlaySheet title="How this score was made" onClose={() => setOpen(false)} zClass="z-[80]"
                              labelledBy="points-explain-title">
                    <div className="space-y-4 text-[15px] text-gray-700 dark:text-gray-300">
                        <p>
                            {summary ? <>{summary}</> : <>This workout</>}
                            {challenge ? <> · {challenge}</> : null}
                            {breakdown.length > 1 ? ". Challenge goals add up; today's order adds +5P when active. New photos do not award points." : "."}
                        </p>
                        <div className="rounded-[20px] px-4 py-4 text-white" style={{background: "#0b0b0c"}}>
                            <div className="grid grid-cols-3 gap-3">
                                {feedTrio(message).map((stat) => (
                                    <div key={stat.label}>
                                        <p className="t-stat text-2xl font-bold" style={{color: stat.label === "Points" ? "var(--volt)" : "#f4f4f5"}}>
                                            {stat.value}
                                        </p>
                                        <p className="t-label text-white/60">{stat.label}</p>
                                    </div>
                                ))}
                            </div>
                        </div>
                        {breakdown.length > 0 && (
                            <div className="space-y-3">
                                {breakdown.map((row, i) => {
                                    const pts = Math.round(Number(row.points) || 0);
                                    const width = Math.max(pts > 0 ? 8 : 0, Math.min(100, Math.round((Math.abs(pts) / Math.max(1, n)) * 100)));
                                    return (
                                        <div key={i}>
                                            <div className="mb-1 flex items-baseline justify-between gap-2">
                                                <span className="t-label text-muted">{row.label}</span>
                                                <span className="t-stat text-sm font-bold">{pts}P{row.raw != null && Number(row.points) !== Number(row.raw) ? "*" : ""}</span>
                                            </div>
                                            <div className="h-2 overflow-hidden rounded-full" style={{background: "var(--surface-2)"}}>
                                                <div className="h-full rounded-full" style={{width: width + "%", background: pts > 0 ? "var(--volt)" : "var(--hairline)"}}/>
                                            </div>
                                            <div className="mt-1">{pointsRowExplain(row)}</div>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                        {starred && (
                            <p className="text-[14px] text-gray-500 dark:text-gray-400">
                                * A cap trimmed this. {Math.round(Number(raw) || 0)}P before limits, {Math.round(n)}P counted.
                            </p>
                        )}
                    </div>
                </OverlaySheet>
            )}
        </>
    );
}


const SPORT_TITLES = {
    Run: "Run",
    TrailRun: "Trail run",
    Ride: "Ride",
    VirtualRide: "Ride",
    GravelRide: "Ride",
    MountainBikeRide: "Ride",
    WeightTraining: "Strength",
    Workout: "Workout",
    Tennis: "Tennis",
    Walk: "Walk",
    Swim: "Swim",
};

export function workoutTitle(message) {
    const summary = String(message?.workout_summary || "");
    const sport = summary.match(/\d+\s*min\s+([A-Za-z]+)/);
    if (sport) return SPORT_TITLES[sport[1]] || sport[1];
    const head = summary.split("·")[0].trim();
    return head || "Workout";
}

export function feedTrio(message) {
    const summary = String(message?.workout_summary || "");
    const minutes = summary.match(/(\d+)\s*min/);
    const km = summary.match(/([\d.]+)\s*km/);
    const points = message?.points_capped;
    const hasPoints = points != null && points !== "";
    const cappedN = Math.round(Number(points) || 0);
    const rawN = Math.round(Number(message?.points_raw) || 0);
    const limited = hasPoints && rawN > cappedN;
    return [
        {label: "Distance", value: km ? Number(km[1]).toFixed(1) : "—", unit: km ? "km" : ""},
        {label: "Time", value: minutes ? minutes[1] : "—", unit: minutes ? "min" : ""},
        {label: "Points", value: hasPoints ? String(cappedN) : "—", unit: hasPoints ? (limited && cappedN === 0 ? "capped" : "pts") : ""},
    ];
}

function FeedStats({message, mine}) {
    const stats = feedTrio(message);
    return (
        <div className="mt-3 grid grid-cols-3 gap-2">
            {stats.map((stat) => (
                <div key={stat.label} className="min-w-0">
                    <p className="t-stat text-lg font-bold text-ink-950 dark:text-white"
                       style={stat.label === "Points" ? {color: mine ? "var(--volt)" : "var(--other)"} : undefined}>
                        {stat.value}
                        {stat.unit ? <span className="ml-1 text-xs font-semibold text-muted">{stat.unit}</span> : null}
                    </p>
                    <p className="t-label text-muted">{stat.label}</p>
                </div>
            ))}
        </div>
    );
}

function cleanBody(text) {
    return displayCoachText(text);
}

function cardSurface(mine) {
    return {
        background: "var(--surface-1)",
        border: mine ? "1px solid var(--volt)" : "1px solid var(--hairline)",
        borderRadius: 20,
    };
}

function PictureFrame({src, alt, label, onClick, tall = false}) {
    return (
        <button type="button" onClick={onClick}
                className="block min-w-0 overflow-hidden rounded-[16px] bg-ink-950 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-volt-400">
            <img src={src} alt={alt} className={(tall ? "max-h-[28rem] " : "aspect-[4/5] ") + "w-full object-cover"}/>
            <span className="block px-2.5 py-2 text-xs font-semibold text-white/80">{label}</span>
        </button>
    );
}

function ActivityPictures({message, name, title, onOpen, tall = false}) {
    const shown = displayedActivityPicture(message);
    const picture = useProtectedImage(shown?.url, "card");
    if (!picture.src || !shown) return null;
    const edited = shown.kind === "edit";
    const caption = edited ? cleanBody(shown.reply?.body) : null;
    return (
        <div className={tall ? "" : "mt-3 px-4"}>
            <PictureFrame
                src={picture.src}
                alt={edited ? `Coach edit of ${name}'s ${title}` : `Photo from ${name}`}
                label={edited ? "Coach edit" : "Photo"}
                tall={tall}
                onClick={() => onOpen(0)}
            />
            {caption ? (
                <p className="mt-2 text-sm leading-snug text-muted">{caption}</p>
            ) : null}
        </div>
    );
}

function galleryCardsFor(message, name, persona) {
    const shown = displayedActivityPicture(message);
    if (!shown) return [];
    const edited = shown.kind === "edit";
    return [{
        image: shown.url,
        title: edited ? "Coach edit" : "Photo",
        caption: cleanBody(shown.reply?.body) || (edited
            ? `${persona?.name || "Coach"} edited this photo`
            : `${name}'s photo`),
        athlete_name: name,
        persona_name: edited ? (persona?.name || message.persona_name) : undefined,
        thread_id: message.id,
        thread_reacts: message.reacts,
    }];
}

function CoachLine({persona, body, compact = false}) {
    if (!String(body || "").trim()) return null;
    const accent = accentHex(persona?.theme_color);
    if (compact) {
        return (
            <div className="mt-3 rounded-[16px] border-l-2 px-3 py-2"
                 style={{background: "var(--surface-2)", borderLeftColor: accent}}>
                {persona?.name && (
                    <p className="mb-0.5 text-[11px] font-bold uppercase tracking-wider" style={{color: accent}}>
                        {persona.name}
                    </p>
                )}
                <p className="min-w-0 text-sm leading-snug break-words">{body}</p>
            </div>
        );
    }
    return (
        <div className="mt-3 flex items-start gap-2 rounded-[20px] px-3 py-2" style={{background: "var(--surface-2)"}}>
            <PersonaAvatar persona={persona} size={28}/>
            <p className="min-w-0 flex-1 text-sm leading-snug break-words">{body}</p>
        </div>
    );
}

export function ActivityCoachPost({message, persona, canReply, defaultOpen, competitionId, visionCapable, hero = false, meId = null, compactCoach = false}) {
    const {data: me} = useGetUserByIdQuery("me");
    const mine = (meId ?? me?.id) != null && message.workout_user_id === (meId ?? me?.id);
    const coachBody = cleanBody(message.body);
    const gallery = galleryCardsFor(message, message.athlete_name || "Athlete", persona);
    const [lightbox, setLightbox] = useState(null);
    const [detailOpen, setDetailOpen] = useState(false);
    const [shareOpen, setShareOpen] = useState(false);
    const showThread = canReply || threadReplies(message).length > 0;
    const title = workoutTitle(message);
    const name = message.athlete_name || "Athlete";
    const shownPic = displayedActivityPicture(message);
    return (
        <ActivityReactProvider message={message}>
        <article className="relative min-w-0 overflow-hidden text-ink-950 dark:text-white" style={cardSurface(mine)}>
            <header className="flex items-center gap-3 px-4 pt-4">
                <ProfileAvatar
                    user={{
                        profile_picture: message.athlete_profile_picture,
                        first_name: message.athlete_name,
                        echoes_held: message.athlete_echoes_held,
                    }}
                    size={40}/>
                <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                        <p className="truncate font-semibold leading-tight">{name}</p>
                        <p className="shrink-0 text-xs text-muted">{timeAgo(message.posted_at)}</p>
                    </div>
                    <p className="truncate text-sm text-ink-950 dark:text-white">{title}</p>
                </div>
                <button type="button" onClick={() => setDetailOpen(true)}
                        className="shrink-0 min-h-[44px] rounded-full px-3 text-xs font-bold text-muted"
                        style={{border: "1px solid var(--hairline)"}}
                        aria-label={`Activity detail for ${name}'s ${title}`}>
                    Details
                </button>
                {message.photo_action && (
                    <PhotoPost
                        competitionId={competitionId}
                        parentId={message.id}
                        visionCapable={Boolean(visionCapable)}
                        purpose={message.photo_action}
                        variant="ghost"
                    />
                )}
            </header>
            <ActivityPictures message={message} name={name} title={title}
                              onOpen={(index) => setLightbox(index)}/>
            <div className="px-4 pb-4">
                <FeedStats message={message} mine={mine}/>
                {!!message.order_ribbon && (
                    <div className="mt-2"><OrderRibbon show/></div>
                )}
                <CoachLine persona={persona} body={coachBody} compact={compactCoach}/>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                        <ActivityStampIcons/>
                        <ActivityStampButton/>
                        <button
                            type="button"
                            onClick={() => setShareOpen(true)}
                            aria-label={`Share ${name}'s ${title} recap`}
                            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3 text-xs font-bold text-muted hover:text-white transition"
                            style={{border: "1px solid var(--hairline)"}}
                        >
                            <Share2 className="h-3.5 w-3.5" aria-hidden="true"/>
                            Share
                        </button>
                    </div>
                    <PointsChip capped={message.points_capped} raw={message.points_raw}
                                size={hero ? "lg" : "md"} message={message} mine={mine}/>
                </div>
                {showThread && (
                    <CoachThread message={message} persona={persona} canReply={canReply}
                                 defaultOpen={defaultOpen} className="mt-2"/>
                )}
            </div>
            {lightbox != null && gallery.length > 0 && (
                <RoastGallery
                    cards={gallery}
                    index={Math.min(lightbox, gallery.length - 1)}
                    onIndex={setLightbox}
                    onClose={() => setLightbox(null)}/>
            )}
            {detailOpen && (
                <OverlaySheet title={`${name} · ${title}`} onClose={() => setDetailOpen(false)}>
                    <p className="text-xs text-muted">{timeAgo(message.posted_at)}</p>
                    <ActivityPictures message={message} name={name} title={title} tall
                                      onOpen={(index) => setLightbox(index)}/>
                    <FeedStats message={message} mine={mine}/>
                    <CoachLine persona={persona} body={coachBody}/>
                    <div className="mt-3">
                        <button
                            type="button"
                            onClick={() => { setDetailOpen(false); setShareOpen(true); }}
                            className="inline-flex min-h-[44px] items-center gap-1.5 btn-plate-ink px-4 py-2 text-xs font-bold"
                        >
                            <Share2 className="h-3.5 w-3.5" aria-hidden="true"/>
                            Share recap card
                        </button>
                    </div>
                    {showThread && (
                        <CoachThread message={message} persona={persona} canReply={canReply}
                                     defaultOpen className="mt-2"/>
                    )}
                </OverlaySheet>
            )}
            {shareOpen && (
                <ShareMomentModal
                    title={title}
                    athleteName={name}
                    competitionName={message.competition_name}
                    stats={feedTrio(message)}
                    roast={coachBody}
                    personaName={persona?.name || message.persona_name || "Coach"}
                    imageUrl={shownPic?.url || null}
                    onClose={() => setShareOpen(false)}
                />
            )}
        </article>
        </ActivityReactProvider>
    );
}

export function WorkoutCoachNote({workoutId}) {
    const {data} = useGetWorkoutCoachMessageQuery(workoutId, {skip: typeof workoutId !== "number"});
    const message = messageResults(data).find((row) => row.kind === "activity" && row.workout === workoutId);
    if (!message) return null;
    const persona = {
        avatar: message.persona_avatar,
        profile_picture: message.persona_profile_picture,
        theme_color: message.persona_theme_color,
        name: message.persona_name,
    };
    return (
        <div className="mb-4">
            <ActivityCoachPost
                message={message}
                persona={persona}
                canReply={false}
                competitionId={message.competition_id}
                meId={message.workout_user_id}
            />
        </div>
    );
}


function PhotoMessage({message, persona, canReply, defaultOpen, now}) {
    const {data: me} = useGetUserByIdQuery("me");
    const mine = me?.id != null && message.author_id === me.id;
    const name = message.author_name || "Participant";
    const gallery = galleryCardsFor(message, name, persona);
    const [lightbox, setLightbox] = useState(null);
    return (
        <article className="min-w-0 overflow-hidden text-ink-950 dark:text-white" style={cardSurface(mine)}>
            <header className="flex items-center gap-3 px-4 pt-4">
                <ProfileAvatar
                    user={{profile_picture: message.author_profile_picture, first_name: message.author_name}}
                    size={40}/>
                <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                        <p className="truncate font-semibold leading-tight">{name}</p>
                        <p className="shrink-0 text-xs text-muted">{timeAgo(message.posted_at)}</p>
                    </div>
                    <p className="truncate text-sm">Photo</p>
                </div>
            </header>
            <ActivityPictures message={message} name={name} title="photo"
                              onOpen={(index) => setLightbox(index)}/>
            <span className="sr-only">{elapsedSince(message.posted_at, now)}</span>
            <div className="px-4 py-3">
                {cleanBody(message.body) && (
                    <p className="text-[15px] leading-relaxed break-words">{cleanBody(message.body)}</p>
                )}
                <CoachThread message={message} persona={persona} canReply={canReply} defaultOpen={defaultOpen}/>
            </div>
            {lightbox != null && gallery.length > 0 && (
                <RoastGallery
                    cards={gallery}
                    index={Math.min(lightbox, gallery.length - 1)}
                    onIndex={setLightbox}
                    onClose={() => setLightbox(null)}/>
            )}
        </article>
    );
}


export function AnnouncementPost({message, persona, canReply, defaultOpen, compactCoach = false}) {
    const kind = feedKindLabel(message.kind);
    const coachBody = cleanBody(message.body);
    const {src} = useProtectedImage(message.image, "card");
    const [lightbox, setLightbox] = useState(false);
    return (
        <FeedCard>
            <p className="mb-2 flex items-baseline justify-between gap-2">
                <span className="t-caption text-muted">
                    {kind}
                </span>
                <span className="text-xs text-gray-400">{timeAgo(message.posted_at)}</span>
            </p>
            <CoachSpeech persona={persona} compact={compactCoach}>{coachBody}</CoachSpeech>
            {src && (
                <button type="button" onClick={() => setLightbox(true)}
                        aria-label={kind === "Echo" ? "View Echo art" : `View ${kind}`}
                        className="mt-3 block w-full cursor-pointer overflow-hidden rounded-2xl focus:outline-none focus:ring-2 focus:ring-volt-400">
                    <img src={src} alt="" className="max-h-56 w-full object-cover"/>
                </button>
            )}
            {message.athlete_name && (
                <p className="mt-2 pl-[36px] text-xs text-gray-400">→ {message.athlete_name}</p>
            )}
            <CoachThread message={message} persona={persona} canReply={canReply} defaultOpen={defaultOpen}/>
            {lightbox && src && (
                <RoastGallery
                    cards={[{
                        image: message.image,
                        title: kind,
                        caption: message.body || "",
                        subline: message.athlete_name ? `→ ${message.athlete_name}` : "",
                        thread_id: message.id,
                        thread_reacts: message.reacts,
                    }]}
                    index={0} onIndex={() => {}} onClose={() => setLightbox(false)}/>
            )}
        </FeedCard>
    );
}


function OnDutyStrip({config, persona}) {
    const enabled = Boolean(config?.enabled);
    const accent = accentHex(persona?.theme_color);
    return (
        <div className="mb-3 flex items-center gap-2.5 px-1" style={coachAccentStyle(accent)}>
            <PersonaAvatar persona={persona} size={32} glow={false}/>
            <div className="min-w-0">
                <p className="font-display text-xs uppercase tracking-wider flex items-center gap-2">
                    <span className="truncate">{persona?.name || "Coach"}</span>
                    <span className={"inline-block h-2 w-2 rounded-full shrink-0 " +
                        (enabled ? "" : "bg-gray-400")}
                          style={enabled ? {backgroundColor: accent, boxShadow: `0 0 10px ${accent}88`} : undefined}
                          aria-hidden="true"/>
                </p>
                <p className="text-xs text-gray-500 dark:text-gray-400" style={enabled ? {color: accent} : undefined}>
                    {enabled ? "On duty" : "Benched"}
                </p>
            </div>
        </div>
    );
}


function DayRule({label}) {
    return <PaneHead title={label} />;
}


export function CoachCorner({competition, isOwner}) {
    // The Drill Instructor's presence on the competition page: latest
    // coach messages for this competition + a setup CTA for owners.
    const pollFast = usePollingInterval(60000);
    const [waitForEdit, setWaitForEdit] = useState(false);
    const {data: configs} = useGetDrillConfigsQuery();
    const config = (configs || []).find((c) => c.competition === competition.id) || null;
    const {data: page} = useGetDrillMessagesQuery(
        {competition: competition.id, limit: FEED_PAGE, offset: 0},
        {pollingInterval: waitForEdit ? 2000 : pollFast, skip: !config}
    );
    const [fetchMore, {isFetching: moreBusy}] = useLazyGetDrillMessagesQuery();
    const [showConfigModal, setShowConfigModal] = useState(false);

    // Deep link from the Coach page's "Respond" button
    // (/competition/<id>?reply=<messageId>): scroll Coach's Corner into
    // view and open the matching thread (defaultOpen below).
    // ?coach=setup (from the Coach page's "Set up your coach") opens the
    // config modal directly for owners.
    const [searchParams, setSearchParams] = useSearchParams();
    const replyTargetId = parseInt(searchParams.get("reply") || "", 10) || null;
    useEffect(() => {
        if (searchParams.get("coach") !== "setup" || !isOwner) return;
        setShowConfigModal(true);
        const next = new URLSearchParams(searchParams);
        next.delete("coach");
        setSearchParams(next, {replace: true});
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [searchParams, isOwner]);
    const cornerRef = React.useRef(null);
    const loaded = messageResults(page);
    useEffect(() => {
        setWaitForEdit(feedHasPendingEdit(loaded));
    }, [page]);
    useSfxObserver(`feed:${competition.id}`, feedSfxItems(loaded), Boolean(page));
    useEffect(() => {
        if (!replyTargetId || !config) return;
        const el = document.getElementById(`post-${replyTargetId}`) || cornerRef.current;
        el?.scrollIntoView({behavior: "smooth", block: "start"});
    }, [replyTargetId, config, loaded.length]);
    useEffect(() => {
        if (!replyTargetId || !page) return;
        if (loaded.some((m) => m.id === replyTargetId)) return;
        if (loaded.length >= (page.count || 0)) return;
        fetchMore({competition: competition.id, limit: FEED_PAGE, offset: loaded.length});
    }, [replyTargetId, page, loaded, fetchMore, competition.id]);

    if (!config) {
        if (!isOwner) {
            return (
                <div className="mb-4 rounded-3xl glass-card text-ink-950 dark:text-white">
                    <EmptyState
                        title="Coach isn’t on yet"
                        body="Ask the organizer to Activate the AI coach. Meanwhile, log a workout or check the leaderboard."
                        persona={{avatar: "megaphone", theme_color: "#d7ff3e"}}
                    />
                </div>
            );
        }
        return (
            <div className="mb-4 relative overflow-hidden rounded-3xl glass-card text-ink-950 dark:text-white">
                <div className="pointer-events-none absolute -top-16 -right-10 h-40 w-40 rounded-full bg-white/10 blur-3xl"/>
                <div className="relative flex flex-wrap items-center gap-4 p-5">
                    <img src="/personas/megaphone.svg" alt="" className="h-14 w-14 rounded-full animate-float-slow shrink-0"/>
                    <div className="flex-1 min-w-0">
                        <p className="font-display text-sm uppercase tracking-wider">Unleash the coach</p>
                        <p className="text-xs text-gray-600 dark:text-gray-400 mt-0.5">An AI coach that comments on every workout - with push pings to keep everyone honest.</p>
                    </div>
                    <button onClick={() => setShowConfigModal(true)}
                            className="shrink-0 btn-plate px-4 py-2.5 min-h-[44px] text-xs font-bold transition">
                        Activate
                    </button>
                </div>
                {showConfigModal && <DrillInstructorConfigForm competition={competition} setModalState={setShowConfigModal}/>}
            </div>
        );
    }

    const persona = config.persona_detail || {};
    const all = loaded;
    const roots = all.filter((m) => m.kind !== "echo" && m.kind !== "claim" && m.kind !== "war");
    const hidden = Math.max(0, (page?.count || all.length) - all.length);
    const groups = groupByDay(roots);

    function renderMessage(m) {
        const threadPersona = {
            avatar: m.persona_avatar,
            profile_picture: m.persona_profile_picture,
            theme_color: m.persona_theme_color,
            name: m.persona_name,
        };
        const canReply = Boolean(config.enabled && m.kind === "activity");
        const open = m.id === replyTargetId;
        const sameCoach = Boolean(persona?.name && m.persona_name === persona.name);
        let post;
        if (m.kind === "photo") {
            post = (
                <PhotoMessage message={m} persona={threadPersona} canReply={false}
                              defaultOpen={open} now={Date.now()}/>
            );
        } else if (m.kind === "activity") {
            post = (
                <ActivityCoachPost message={m} persona={threadPersona} canReply={canReply}
                                   defaultOpen={open}
                                   competitionId={competition.id}
                                   visionCapable={config.vision_capable}
                                   compactCoach={sameCoach}/>
            );
        } else {
            post = (
                <AnnouncementPost message={m} persona={threadPersona} canReply={canReply}
                                  defaultOpen={open} compactCoach={sameCoach}/>
            );
        }
        return (
            <li key={m.id} id={`post-${m.id}`} className="min-w-0">
                <Isolate>{post}</Isolate>
            </li>
        );
    }

    return (
        <div ref={cornerRef} className="mb-4">
            <OnDutyStrip config={config} persona={persona}/>
            <CoachHandover configId={config.id} enabled={config.enabled}/>
            {all.length > 0 ? (
                <>
                    {roots.length === 0 && (
                        <p className="px-1 pb-3 text-sm text-gray-400">No posts yet.</p>
                    )}
                    <div className="space-y-4">
                        {groups.map((g) => (
                            <section key={g.label}>
                                <DayRule label={g.label}/>
                                <ul className="space-y-3">
                                    {g.items.map(renderMessage)}
                                </ul>
                            </section>
                        ))}
                    </div>
                    {hidden > 0 && (
                        <button type="button"
                                disabled={moreBusy}
                                onClick={() => fetchMore({
                                    competition: competition.id,
                                    limit: FEED_PAGE,
                                    offset: all.length,
                                })}
                                className="mt-4 w-full min-h-[44px] btn-ghost text-sm font-bold transition disabled:opacity-50">
                            Show {Math.min(hidden, FEED_PAGE)} more
                        </button>
                    )}
                </>
            ) : (
                <article style={cardSurface(false)}>
                    <MissingCard
                        title="No workouts in the feed"
                        body="Scored sessions from the field show up here."
                        action="Log a workout."
                        when="The coach comments once scoring finishes, usually within a minute."
                    />
                    <div className="px-4 pb-4 text-center">
                        <button type="button" onClick={() => window.dispatchEvent(new Event("wc:open-log"))}
                                className="min-h-[44px] btn-plate px-5 text-sm font-bold">
                            Log a workout
                        </button>
                    </div>
                </article>
            )}
            {showConfigModal && <DrillInstructorConfigForm competition={competition} setModalState={setShowConfigModal}/>}
        </div>
    );
}

