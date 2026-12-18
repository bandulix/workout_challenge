import React from "react";
import {ChevronRight} from "lucide-react";
import {useGetExpeditionByCompetitionQuery} from "../utils/reducers/competitionsSlice";
import {isChallengeRunning, lastChallenge} from "../utils/challenge";
import {ExpeditionRouteMap} from "./ExpeditionPanel";
import ProfileAvatar from "./ProfileAvatar";
import {DogTagRow} from "./gameBits";
import SeasonDrop from "./SeasonDrop";
import useWideLayout from "../utils/useWideLayout";

/** The running expedition Home should lead with. Prefers the rival card's challenge. */
export function pickSeasonChallenge(competitions, preferred) {
    const list = Array.isArray(competitions) ? competitions : Object.values(competitions || {});
    const running = list.filter((challenge) => isChallengeRunning(challenge) && challenge.expedition_enabled);
    if (!running.length) return null;
    if (preferred && running.some((challenge) => String(challenge.id) === String(preferred.id))) return preferred;
    return lastChallenge(running);
}

function shownPercent(value) {
    const number = Math.max(0, Math.min(100, Number(value) || 0));
    return Number.isInteger(number) ? String(number) : number.toFixed(1).replace(/\.0$/, "");
}

// Identity first, route under it. Same wash, no second rectangle, no overlay.
export default function SeasonBoard({competitionId, user, onOpen}) {
    const wide = useWideLayout();
    const {data: expedition, isLoading} = useGetExpeditionByCompetitionQuery(competitionId, {skip: !competitionId});
    // A fresh log redraws the route so the save is seen landing on the trail.
    const [drawKey, setDrawKey] = React.useState(0);
    React.useEffect(() => {
        const onLogged = () => setDrawKey((k) => k + 1);
        window.addEventListener("wc:logged", onLogged);
        return () => window.removeEventListener("wc:logged", onLogged);
    }, []);
    if (!competitionId) return null;
    if (isLoading && !expedition) {
        return <div aria-hidden="true" className="season-bleed mb-4 min-h-72 animate-pulse"/>;
    }
    if (!expedition?.enabled || !Array.isArray(expedition.milestones)) return null;

    const progress = Math.max(0, Math.min(100, Number(expedition.progress_percent) || 0));
    const pace = Number(expedition.pace_percent);
    const hasPace = Number.isFinite(pace) && pace > 0;
    const title = expedition.route_title || expedition.objective_title || "Expedition";
    const count = Number(expedition.participant_count) || 0;
    const percentLabel = shownPercent(progress);

    return (
        <>
            <SeasonDrop/>
            <button
                aria-label={`Open the trail: ${title}, ${percentLabel}% trail complete`}
                className="season-bleed mb-0 block overflow-hidden pb-5 text-left text-ink-950 dark:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-volt-400"
                onClick={onOpen}
                type="button"
            >
                {/* Percent stays the hero number (text-5xl, not text-6xl).
                    The user name is on its own line under that row so a
                    ~390px phone can show the full name. It used to share
                    the row and ellipsize to a couple of characters. */}
                <div className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-3 px-5 pt-6 sm:pt-7 md:gap-x-4">
                    <ProfileAvatar className="shrink-0" size={52} user={user}/>
                    <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                            <p className="t-pane min-w-0 text-muted">{title}</p>
                            <p className="mt-0.5 text-xs text-muted">
                                Crew trail complete{hasPace ? ` · target pace ${shownPercent(pace)}%` : ""}
                            </p>
                        </div>
                        <p className="shrink-0 font-display text-5xl leading-none tabular-nums text-volt-400 sm:text-6xl">{percentLabel}%</p>
                    </div>
                    <h1 className="t-hero col-start-2 break-words">{user?.first_name}</h1>
                </div>
                {Array.isArray(user?.dog_tags) && user.dog_tags.length > 0 && (
                    <div className="px-5 pt-3">
                        <DogTagRow tags={user.dog_tags}/>
                    </div>
                )}
                <div className="mt-5 sm:mt-4 md:mt-3">
                    {/* Phone keeps the intrinsic trail. On the short fold the
                        same art is stretched across the hero so it is not a
                        small graphic floating under the name. */}
                    <ExpeditionRouteMap expedition={expedition} fillWidth={wide} key={drawKey} progress={progress} stage/>
                </div>
                <div className="flex items-center justify-between px-5 pb-1 pt-2">
                    <span className="text-sm text-muted">
                        {count} on the trail
                    </span>
                    <ChevronRight aria-hidden="true" className="h-5 w-5 text-muted"/>
                </div>
            </button>
        </>
    );
}
