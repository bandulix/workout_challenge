import React from "react";
import {Check, Clock, Shield, Sparkles, Users, Zap} from "lucide-react";
import {useGetSquadBoostQuery, useLaunchSquadBoostMutation} from "../utils/reducers/competitionsSlice";
import {toast} from "../utils/toasts";
import {errText} from "../utils/errors";
import {paneCardClass} from "./uiBits";

export function formatBoostTimeLeft(seconds) {
    const total = Math.max(0, Math.floor(Number(seconds) || 0));
    if (total <= 0) return "Ended";
    const hours = Math.floor(total / 3600);
    const mins = Math.floor((total % 3600) / 60);
    if (hours >= 1) return `${hours}h ${mins}m left`;
    return `${Math.max(1, mins)}m left`;
}

function memberInitial(member) {
    return String(member?.first_name || member?.username || "?").trim().charAt(0).toUpperCase() || "?";
}

export function SquadBoostContent({
    data,
    compact = false,
    onLaunch,
    launching = false,
    onLogSession,
}) {
    if (!data) return null;
    const active = data.active;
    const defaults = data.defaults || {target_members: 3, min_minutes: 20, reward_points: 15, reward_shield: true};
    const triggerLog = onLogSession || (() => window.dispatchEvent(new Event("wc:open-log")));

    if (!active) {
        if (!data.can_launch) return null;
        return (
            <section
                aria-label="48h Squad Boost"
                className={(compact ? "mb-4 " : "mb-4 ") + paneCardClass}
            >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex min-w-0 flex-1 items-start gap-3">
                        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-white">
                            <Users className="h-5 w-5" aria-hidden="true"/>
                        </span>
                        <div className="min-w-0 flex-1">
                            <p className="t-label text-muted">Co-op Quest · 48h</p>
                            <h2 className="mt-0.5 text-sm font-extrabold text-white">Squad Boost</h2>
                            <p className="mt-0.5 text-xs text-muted">
                                Rally {defaults.target_members} crew to log any {defaults.min_minutes}+ min session in 48h
                                {defaults.reward_points > 0 ? ` for +${defaults.reward_points}P` : ""}
                                {defaults.reward_shield ? " & a Streak Shield." : "."}
                            </p>
                        </div>
                    </div>
                    <button
                        type="button"
                        disabled={launching}
                        onClick={onLaunch}
                        className="inline-flex min-h-[44px] w-full shrink-0 items-center justify-center gap-1.5 btn-plate px-4 py-2 text-xs font-bold disabled:opacity-50 sm:w-auto"
                    >
                        <Zap className="h-3.5 w-3.5" aria-hidden="true"/>
                        {launching ? "Starting…" : "Start 48h Boost"}
                    </button>
                </div>
            </section>
        );
    }

    const unlocked = Boolean(active.unlocked);
    const target = Math.max(1, Number(active.target_members) || 1);
    const completed = Math.max(0, Number(active.completed_count) || 0);
    const pct = Math.min(100, Math.round((completed / target) * 100));
    const members = Array.isArray(active.completed_members) ? active.completed_members : [];
    const emptySlots = Math.max(0, target - members.length);

    return (
        <section
            aria-label={active.title || "48h Squad Boost"}
            className={"mb-4 " + paneCardClass + (unlocked ? " ring-1 ring-volt-400/75" : "")}
        >
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                    <span className={"inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wider " +
                        (unlocked ? "bg-volt-400 text-ink-950" : "bg-white/10 text-white")}>
                        {unlocked ? <Sparkles className="h-3 w-3" aria-hidden="true"/> : <Users className="h-3 w-3" aria-hidden="true"/>}
                        {unlocked ? "Unlocked" : "48h Squad Boost"}
                    </span>
                    {!unlocked && (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-muted tabular-nums">
                            <Clock className="h-3.5 w-3.5" aria-hidden="true"/>
                            {formatBoostTimeLeft(active.seconds_remaining)}
                        </span>
                    )}
                </div>
                <div className="flex items-center gap-1.5">
                    {active.reward_points > 0 && (
                        <span className={"rounded-full px-2 py-0.5 text-xs font-extrabold tabular-nums " +
                            (unlocked ? "bg-volt-400 text-ink-950" : "bg-white/10 text-muted")}>
                            +{active.reward_points}P
                        </span>
                    )}
                    {active.reward_shield && (
                        <span className={"inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-bold " +
                            (unlocked ? "bg-volt-400/20 text-volt-300" : "bg-white/10 text-muted")}>
                            <Shield className="h-3 w-3" aria-hidden="true"/>
                            Shield
                        </span>
                    )}
                </div>
            </div>

            <div className="mt-2.5 flex items-baseline justify-between gap-2">
                <p className="text-sm font-bold text-white">
                    {unlocked
                        ? `Crew boost unlocked! ${completed} of ${target} logged ${active.min_minutes}+ min.`
                        : `${completed} of ${target} crew logged a ${active.min_minutes}+ min session`}
                </p>
                <span className="shrink-0 text-xs font-bold tabular-nums text-muted">{pct}%</span>
            </div>

            <div
                className="mt-2 h-2 w-full overflow-hidden rounded-full bg-white/10"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={target}
                aria-valuenow={Math.min(completed, target)}
                aria-label={`Squad Boost progress: ${completed} of ${target} crew members`}
            >
                <div
                    className={"h-full rounded-full transition-all " + (unlocked || active.user_completed ? "bg-volt-400" : "bg-[var(--other)]")}
                    style={{width: `${pct}%`}}
                />
            </div>

            <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <ul className="flex flex-wrap items-center gap-2" aria-label="Qualifying crew members">
                    {members.map((member) => (
                        <li key={member.id} className="inline-flex items-center gap-1.5 rounded-full bg-white/10 py-1 pl-1 pr-2.5 text-xs font-semibold text-white">
                            <span
                                className="flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-extrabold"
                                style={{
                                    background: member.is_you ? "var(--volt)" : "var(--other)",
                                    color: "#0b0b0c",
                                }}
                                aria-hidden="true"
                            >
                                {memberInitial(member)}
                            </span>
                            <span>{member.is_you ? "You" : member.first_name}</span>
                            <Check className="h-3.5 w-3.5 text-volt-400" aria-hidden="true"/>
                        </li>
                    ))}
                    {Array.from({length: Math.min(emptySlots, compact ? 3 : 6)}, (_, index) => (
                        <li
                            key={`open-${index}`}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-dashed border-white/25 text-xs text-muted"
                            aria-label="Open crew slot"
                        >
                            +
                        </li>
                    ))}
                </ul>

                {!unlocked && !active.user_completed ? (
                    <button
                        type="button"
                        onClick={triggerLog}
                        className="inline-flex min-h-[44px] w-full shrink-0 items-center justify-center btn-plate px-4 py-2 text-xs font-bold sm:w-auto"
                    >
                        Log {active.min_minutes}+ min
                    </button>
                ) : active.user_completed && !unlocked ? (
                    <span className="inline-flex self-start items-center gap-1 rounded-full bg-volt-400/15 px-3 py-1.5 text-xs font-bold text-volt-300 sm:self-auto">
                        <Check className="h-3.5 w-3.5" aria-hidden="true"/> You’re in
                    </span>
                ) : null}
            </div>
        </section>
    );
}

export default function SquadBoostCard({competitionId, compact = false, onLogSession}) {
    const {data, isLoading} = useGetSquadBoostQuery(competitionId, {skip: !competitionId});
    const [launchBoost, {isLoading: launching}] = useLaunchSquadBoostMutation();

    if (!competitionId || isLoading || !data) return null;

    async function handleLaunch() {
        try {
            await launchBoost({id: competitionId}).unwrap();
            toast.success("48h Squad Boost started!");
        } catch (err) {
            toast.error(errText(err, "Could not start Squad Boost right now."));
        }
    }

    return (
        <SquadBoostContent
            data={data}
            compact={compact}
            onLaunch={handleLaunch}
            launching={launching}
            onLogSession={onLogSession}
        />
    );
}
