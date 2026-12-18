import React, {useEffect, useMemo, useState} from "react";
import {Timer} from "lucide-react";
import PersonaAvatar from "./PersonaAvatar";
import {PaneHead} from "./uiBits";
import {coachAccentStyle, accentHex} from "./gameBits";
import {useGetCoachBallotQuery, useVoteCoachPersonaMutation} from "../utils/reducers/drillInstructorSlice";
import usePollingInterval from "../utils/usePollingInterval";
import {playSfx} from "../utils/sfx";
import {toast} from "../utils/toasts";
import {errText} from "../utils/errors";

function formatCountdown(iso, now) {
    if (!iso) return "";
    const ms = new Date(iso).getTime() - now;
    if (ms <= 0) return "any moment";
    const total = Math.floor(ms / 1000);
    const d = Math.floor(total / 86400);
    const h = Math.floor((total % 86400) / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    if (d > 0) return `${d}d ${h}h ${m}m`;
    if (h > 0) return `${h}h ${m}m ${s}s`;
    return `${m}m ${s}s`;
}

export function sortBallotCandidates(candidates) {
    return [...(candidates || [])].sort((a, b) => {
        const voteDiff = (b.votes || 0) - (a.votes || 0);
        if (voteDiff) return voteDiff;
        const aStock = a.persona?.is_builtin ? 1 : 0;
        const bStock = b.persona?.is_builtin ? 1 : 0;
        if (aStock !== bStock) return aStock - bStock;
        const aCreated = Date.parse(a.persona?.created_at || "") || 0;
        const bCreated = Date.parse(b.persona?.created_at || "") || 0;
        if (aCreated !== bCreated) return bCreated - aCreated;
        return (a.persona?.name || "").localeCompare(b.persona?.name || "");
    });
}

export function pinBallotCandidates(candidates, myVote, currentPersona) {
    const pinned = [];
    const seen = new Set();
    for (const id of [currentPersona, myVote]) {
        if (!id || seen.has(id)) continue;
        const row = (candidates || []).find((c) => c.persona?.id === id);
        if (!row) continue;
        pinned.push(row);
        seen.add(id);
    }
    return [...pinned, ...(candidates || []).filter((c) => !seen.has(c.persona?.id))];
}

function useNowTick(active) {
    const [now, setNow] = useState(Date.now());
    useEffect(() => {
        if (!active) return undefined;
        const id = setInterval(() => setNow(Date.now()), 1000);
        return () => clearInterval(id);
    }, [active]);
    return now;
}

export function CoachHandover({configId, enabled}) {
    const {data: ballot} = useGetCoachBallotQuery(configId, {
        skip: !configId,
    });
    const until = ballot?.handover_until;
    const now = useNowTick(Boolean(until));
    const recently = Boolean(ballot?.changed_recently ?? ballot?.changed_this_term);
    if (!enabled || !recently || (until && new Date(until).getTime() <= now)) return null;
    const current = (ballot.candidates || []).find((c) => c.persona.id === ballot.current_persona)?.persona;
    if (!current) return null;
    const previous = ballot.previous_persona;
    return (
        <div className="mb-3 rounded-3xl glass-card px-4 py-3 ring-1 ring-volt-500/40 dark:ring-volt-400/40">
            <p className="t-caption text-muted flex items-center gap-1.5">
                <Timer className="h-3.5 w-3.5"/> New coach
            </p>
            <div className="mt-2 flex items-center gap-3">
                {previous && (
                    <>
                        <PersonaAvatar persona={previous} size={36}/>
                        <span className="text-gray-500 text-sm">→</span>
                    </>
                )}
                <PersonaAvatar persona={current} size={44} glow/>
                <div className="min-w-0">
                    <p className="font-display text-sm uppercase tracking-wide truncate">{current.name}</p>
                    <p className="text-xs text-gray-600 dark:text-gray-400">
                        {previous ? `took over from ${previous.name}` : "took the megaphone"}
                    </p>
                </div>
            </div>
        </div>
    );
}

export default function CoachVoteBox({configs, preferredConfigId}) {
    const votable = (configs || []).filter((c) => c.enabled);
    const [pickedId, setPickedId] = useState(null);
    const configId = votable.some((c) => c.id === pickedId)
        ? pickedId
        : (votable.some((c) => c.id === preferredConfigId) ? preferredConfigId : votable[0]?.id);

    const poll = usePollingInterval(60000);
    const {data: ballot} = useGetCoachBallotQuery(configId, {
        pollingInterval: poll,
        skip: !configId,
    });
    const [vote, {isLoading}] = useVoteCoachPersonaMutation();
    const now = useNowTick(Boolean(ballot?.next_switch_at));
    const [expanded, setExpanded] = useState(false);
    const candidates = useMemo(
        () => pinBallotCandidates(
            sortBallotCandidates(ballot?.candidates),
            ballot?.my_vote,
            ballot?.current_persona,
        ),
        [ballot?.candidates, ballot?.my_vote, ballot?.current_persona],
    );
    const many = candidates.length > 3;
    const shown = expanded ? candidates : candidates.slice(0, 3);

    if (!configId || !ballot) return null;
    const switchAt = Date.parse(ballot.next_switch_at || "");
    const votingOpen = ballot.voting_open ?? (
        Number.isFinite(switchAt) && switchAt - now <= 72 * 60 * 60 * 1000
    );

    // Outside the voting window the box stays hidden entirely - the
    // "opens soon" teaser was noise for six days of the week.
    if (!votingOpen) return null;

    const countdown = formatCountdown(ballot.next_switch_at, now);
    const tiedLeaders = candidates.filter((c) => c.leading && c.votes > 0).length > 1;

    async function pick(personaId) {
        if (isLoading || personaId === ballot.my_vote) return;
        try {
            await vote({configId, persona: personaId}).unwrap();
            playSfx("vote");
        } catch (err) {
            console.error("Coach vote failed", err);
            toast.error(errText(err, "Your vote didn't land. Please try again."));
        }
    }

    return (
        <div>
            <PaneHead title="Vote next week's coach"
                      hint={ballot.vote_count === 0
                          ? "Winner takes the megaphone Monday morning."
                          : `${ballot.vote_count} ${ballot.vote_count === 1 ? "vote" : "votes"} in`}>
                <span className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wider text-muted tabular-nums">
                    <Timer className="h-3.5 w-3.5"/>
                    {countdown}
                </span>
            </PaneHead>
            {votable.length > 1 && (
                <div className="mb-3 flex gap-1.5 overflow-x-auto no-scrollbar">
                    {votable.map((c) => {
                        const on = c.id === configId;
                        return (
                            <button key={c.id} type="button" onClick={() => setPickedId(c.id)}
                                    aria-pressed={on}
                                    className={"shrink-0 rounded-full px-3.5 py-1.5 text-xs font-bold uppercase tracking-wide min-h-[44px] transition " +
                                        (on ? "text-ink-950 shadow-glow-volt" : "btn-glass")}
                                    style={on ? {backgroundColor: accentHex(c.persona_detail?.theme_color || c.persona?.theme_color), color: "#0b0b0c"} : undefined}>
                                {c.competition_name || "Challenge"}
                            </button>
                        );
                    })}
                </div>
            )}
            <p className="px-1 mb-3 text-xs text-gray-500 dark:text-gray-400 leading-relaxed">
                {ballot.vote_count === 0
                    ? "No votes yet. You can change your pick until the switch."
                    : `Switches ${countdown === "any moment" ? "now" : "in " + countdown}. You can change your vote until then.`}
                {tiedLeaders ? " Tied coaches are drawn at random." : ""}
            </p>

            <div className="grid grid-cols-3 items-stretch gap-3">
                {shown.map((c) => {
                    const selected = ballot.my_vote === c.persona.id;
                    const onDuty = ballot.current_persona === c.persona.id;
                    const accent = c.persona.theme_color || "#d7ff3e";
                    return (
                        <button key={c.persona.id} type="button" onClick={() => pick(c.persona.id)}
                                disabled={isLoading}
                                aria-pressed={selected}
                                aria-label={`Vote for ${c.persona.name}`}
                                data-selected={selected ? "true" : undefined}
                                className={"flex h-full min-w-0 flex-col items-center justify-start rounded-3xl glass-card p-3 text-center transition active:scale-[0.97] disabled:opacity-60 " +
                                    (selected ? "" : "hover:bg-white/5")}
                                style={{
                                    ...coachAccentStyle(accent),
                                    ...(selected ? {boxShadow: `0 0 0 2px ${accent}, 0 0 18px ${accent}66`} : {}),
                                }}>
                            <PersonaAvatar persona={c.persona} size={56} glow={selected || onDuty}/>
                            <p className="mt-2 w-full text-[12px] font-bold leading-tight truncate">{c.persona.name}</p>
                            <p className="mt-0.5 w-full truncate text-xs text-gray-400 tabular-nums">
                                {c.votes} {c.votes === 1 ? "vote" : "votes"}
                                {c.leading && c.votes > 0 ? (tiedLeaders ? " · tie" : " · lead") : ""}
                            </p>
                            {selected ? (
                                <p className="mt-1 w-full truncate text-xs font-extrabold uppercase tracking-wide"
                                   style={{color: accent}}>Your vote</p>
                            ) : onDuty ? (
                                <p className="mt-1 w-full truncate text-xs font-extrabold uppercase tracking-wide"
                                   style={{color: accent}}>On duty</p>
                            ) : null}
                        </button>
                    );
                })}
            </div>
            {many ? (
                <button type="button" onClick={() => setExpanded((v) => !v)}
                        className="mt-2 w-full min-h-[44px] rounded-2xl text-sm font-semibold text-ink-950 dark:text-white hover:bg-ink-950/5 dark:hover:bg-white/10 transition">
                    {expanded ? "Show less" : `Show all ${candidates.length}`}
                </button>
            ) : null}
        </div>
    );
}
