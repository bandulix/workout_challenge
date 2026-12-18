import React, {useEffect, useMemo, useState} from "react";
import {Link, useNavigate} from "react-router-dom";
import {Megaphone, ChevronRight, Radio, ScrollText} from "lucide-react";
import {PageWrapper} from "../utils/miscellaneous";

import {SkeletonCard} from "../utils/loaders";
import PersonaAvatar from "../components/PersonaAvatar";
import PortraitWash from "../components/PortraitWash";
import CoachVoteBox, {CoachHandover} from "../components/CoachVoteBox";
import PushOptInCard from "../components/PushOptIn";
import {ActivityCoachPost, feedHasPendingEdit} from "../components/competitionChrome";
import {messageResults, useGetPersonasQuery, useGetDrillConfigsQuery, useGetDrillMessagesQuery, useGetHallOfRoastsQuery} from "../utils/reducers/drillInstructorSlice";
import {HallOfRoasts, SquadOrbit, trainedSummary, coachAccentStyle, accentHex} from "../components/gameBits";
import {useGetCompetitionsQuery} from "../utils/reducers/competitionsSlice";
import {useGetUserByIdQuery} from "../utils/reducers/usersSlice";
import {timeAgo} from "../utils/time";
import {feedKindLabel} from "../utils/feedKindLabel";
import {calendarKey} from "../utils/siteTime";
import usePollingInterval from "../utils/usePollingInterval";
import {usePaneLayout} from "../utils/useWideLayout";
import {feedSfxItems, hallSfxItems, useSfxObserver} from "../utils/sfx";
import {PaneHead} from "../components/uiBits";
import {displayCoachText} from "../utils/coachText";
import {Isolate} from "../utils/miscellaneous";

// ---------------------------------------------------------------------------
// The Coach page: the Drill Instructor as the heart of the app.
// Hero persona card, order of the day, hot-or-not, hall of roasts, pings.
// Single column, mobile-first. The persona roaster lives under Settings.
// ---------------------------------------------------------------------------

const FALLBACK_PERSONA = {name: "Your Coach", tagline: "Waiting for orders.", avatar: "megaphone", theme_color: "#d7ff3e"};

// Mood drives orbit motion + labels; persona theme_color owns chrome accent.



function CoachQuote({message, empty, accentStyle}) {
    const body = message
        ? (message.kind === "photo"
            ? (displayCoachText(message.body) || `${message.author_name || "Someone"} shared a photo in the feed.`)
            : displayCoachText(message.body))
        : null;
    const kind = message ? feedKindLabel(message.kind, "Latest") : null;
    const who = message
        ? (message.kind === "photo" ? message.author_name : message.athlete_name)
        : null;
    const meta = message
        ? [who, message.competition_name, timeAgo(message.posted_at)].filter(Boolean).join(" · ")
        : null;

    return (
        <blockquote className="coach-quote relative overflow-hidden rounded-2xl border-l-2 px-5 py-4 sm:px-6 sm:py-5 animate-pop-in"
                    style={{...accentStyle, borderLeftColor: "var(--coach-accent)"}}>
            <span className="coach-quote-mark" aria-hidden="true">“</span>
            {body ? (
                <>
                    <p className="relative flex flex-wrap items-baseline gap-x-2 gap-y-1">
                        <span className="t-caption text-muted">
                            {kind}
                        </span>
                        {meta && (
                            <span className="text-xs text-gray-500 dark:text-gray-400">{meta}</span>
                        )}
                    </p>
                    <p className="relative mt-2.5 text-[15px] sm:text-[1.05rem] leading-relaxed break-words">
                        {body}
                    </p>
                </>
            ) : (
                <div className="relative">{empty}</div>
            )}
        </blockquote>
    );
}


function coachPersona(persona, message) {
    return {
        avatar: message?.persona_avatar || persona.avatar,
        profile_picture: message?.persona_profile_picture || persona.profile_picture,
        theme_color: message?.persona_theme_color || persona.theme_color,
        name: message?.persona_name || persona.name,
    };
}


function CoachHero({persona, config, message: latest, briefing, ownedCompetitions, mood, lastOwnActivityId, meId}) {
    const trained = trainedSummary(mood);

    function activityCard(message, hero) {
        return (
            <ActivityCoachPost
                message={message}
                persona={coachPersona(persona, message)}
                canReply={Boolean(config?.enabled)}
                defaultOpen={Boolean((message.replies || []).length)}
                competitionId={config.competition}
                visionCapable={Boolean(config.vision_capable)}
                meId={meId}
                hero={hero}
                compactCoach
            />
        );
    }

    // Persona owns chrome (ring, On duty, quote border). Mood still drives
    // orbit motion + sr-only label; sparse rings read --coach-accent.
    const accent = accentHex(persona.theme_color);
    const accentVars = coachAccentStyle(accent);
    return (
        <div className="season-bleed relative overflow-hidden pb-2 text-ink-950 dark:text-white" style={accentVars}>
            <div className="coach-hero-wash" aria-hidden="true"/>
            <div className="relative px-5 pt-7 sm:px-8">
                <div className="flex items-center gap-4 sm:gap-6">
                    <div className="relative shrink-0" title={mood?.label ? `${mood.label}${trained ? ` · ${trained.hint}` : ""}` : undefined}>
                        <SquadOrbit mood={mood} accent={accent} showCaption={false}>
                            <PersonaAvatar persona={persona} size={112} ring={false} glow={false}
                                           className="!w-full !h-full"/>
                        </SquadOrbit>
                        {mood?.label && <span className="sr-only">Mood: {mood.label}</span>}
                    </div>
                    <div className="min-w-0 flex-1">
                        <h1 className="t-hero break-words xl:text-3xl">{persona.name}</h1>
                        <p className="mt-1.5 flex flex-wrap items-center gap-x-2 text-xs font-bold uppercase tracking-[0.18em] text-muted">
                            <span className="inline-flex items-center gap-1.5" style={{color: accent}}>
                                <Radio className="h-3.5 w-3.5"/>{config ? "On duty" : "Coach"}
                            </span>
                            {trained && <span title={trained.hint}>· {trained.label}</span>}
                        </p>
                        {persona.tagline && <p className="mt-2 break-words text-sm italic text-muted">“{persona.tagline}”</p>}
                    </div>
                </div>
            </div>

            <div className="relative space-y-4 px-5 pb-2 sm:px-8">
                    {latest?.kind === "activity" && config ? (
                        <Isolate>{activityCard(latest, latest?.id === lastOwnActivityId)}</Isolate>
                    ) : (
                        <CoachQuote
                            message={latest}
                            accentStyle={accentVars}
                            empty={
                                <div className="relative min-h-[4.5rem]">
                                    <PortraitWash
                                        src={persona.profile_picture}
                                        color={accent}
                                        intensity={0.35}
                                    />
                                    <p className="relative text-[15px] leading-relaxed text-gray-700 dark:text-gray-300">
                                        {config
                                            ? (persona.tagline
                                                ? `“${persona.tagline}” Standing by — log a workout in ${config.competition_name || "your challenge"} and I'll have words.`
                                                : `Standing by. Log a workout in ${config.competition_name || "your challenge"} and I'll have words.`)
                                            : (ownedCompetitions.length > 0
                                                ? "No coach on duty yet. Pick a persona and unleash them on your challenge."
                                                : "Once your challenge's organizer enables the coach, the banter lands here.")}
                                    </p>
                                    {config && (
                                        <button
                                            type="button"
                                            onClick={() => window.dispatchEvent(new Event("wc:open-log"))}
                                            className="relative mt-3 inline-flex min-h-[44px] items-center btn-plate px-4 py-2 text-xs font-bold"
                                        >
                                            Log Session
                                        </button>
                                    )}
                                </div>
                            }
                        />
                    )}
                    {briefing && briefing.id !== latest?.id && (
                        <div className="rounded-2xl glass-well px-5 py-4 animate-pop-in">
                            <p className="flex items-center gap-1.5 t-caption text-muted">
                                <ScrollText className="h-3.5 w-3.5"/> Daily briefing
                            </p>
                            <p className="mt-2 text-[14px] leading-relaxed break-words text-gray-800 dark:text-gray-200">
                                {briefing.body}
                            </p>
                        </div>
                    )}

                    {!config && ownedCompetitions.length > 0 && (
                        <Link to={`/competition/${ownedCompetitions[0].id}?tab=feed&coach=setup`}
                              className="mt-5 inline-flex items-center gap-2 btn-plate px-5 py-2.5 text-sm font-bold transition">
                            <Megaphone className="h-4 w-4"/> Set up your coach <ChevronRight className="h-4 w-4"/>
                        </Link>
                    )}
                </div>
            </div>
        );
    }


function CoachPage() {
    const pollFast = usePollingInterval(60000);
    const {data: user, isLoading: userLoading} = useGetUserByIdQuery('me');
    const {data: configs, isLoading: configsLoading} = useGetDrillConfigsQuery();
    const {data: personas, isLoading: personasLoading} = useGetPersonasQuery();
    const {data: competitions} = useGetCompetitionsQuery();
    const heroConfigId = useMemo(() => {
        const active = (configs || []).filter((c) => c.enabled);
        const sorted = [...active].sort((a, b) => new Date(b.last_posted_at || 0) - new Date(a.last_posted_at || 0));
        return sorted[0]?.competition || null;
    }, [configs]);
    const [waitForEdit, setWaitForEdit] = useState(false);
    const {data: messagesPage} = useGetDrillMessagesQuery(
        // 30, not 15: the pinned daily briefing must stay findable even on
        // a busy day with many activity posts pushing it down the list.
        {competition: heroConfigId, limit: 30, offset: 0},
        {pollingInterval: waitForEdit ? 2000 : pollFast, skip: !heroConfigId},
    );
    const messages = messageResults(messagesPage);
    useEffect(() => {
        setWaitForEdit(feedHasPendingEdit(messages));
    }, [messagesPage]);
    const [mediaReady, setMediaReady] = useState(false);
    useEffect(() => {
        const id = window.setTimeout(() => setMediaReady(true), 0);
        return () => window.clearTimeout(id);
    }, []);
    const {data: hall} = useGetHallOfRoastsQuery(undefined, {
        pollingInterval: pollFast,
        skip: !mediaReady,
    });
    useSfxObserver(`coach-feed:${heroConfigId || "none"}`, feedSfxItems(messages), Boolean(messagesPage));
    useSfxObserver("hall", hallSfxItems(hall), hall !== undefined);

    const isLoading = userLoading || configsLoading || personasLoading;

    const {heroPersona, heroConfig, latestMessage, todayBriefing, lastOwnActivityId} = useMemo(() => {
        const active = (configs || []).filter((c) => c.enabled);
        const sorted = [...active].sort((a, b) => new Date(b.last_posted_at || 0) - new Date(a.last_posted_at || 0));
        const cfg = sorted[0] || null;
        const persona = cfg?.persona_detail
            || (personas || []).find((p) => p.name === "Drill Sergeant")
            || (personas || [])[0]
            || FALLBACK_PERSONA;
        const mine = (cfg
            ? (messages || []).filter((m) => m.config === cfg.id)
            : (messages || []))
            .slice()
            .sort((a, b) => new Date(b.posted_at || 0) - new Date(a.posted_at || 0));
        const own = (user?.id
            ? mine.filter((m) => m.kind === "activity" && m.workout_user_id === user.id)
            : [])[0] || null;
        // The owner's daily briefing is pinned under the hero - but only
        // while it is "of the day" (local calendar date), not forever.
        const today = calendarKey(new Date());
        const briefing = mine.find((m) =>
            m.kind === "briefing" && calendarKey(m.posted_at || 0) === today) || null;
        return {
            heroPersona: persona,
            heroConfig: cfg,
            latestMessage: mine[0] || null,
            todayBriefing: briefing,
            lastOwnActivityId: own?.id || null,
        };
    }, [configs, personas, messages, user?.id]);

    const ownedCompetitions = useMemo(() => {
        if (!competitions || !user) return [];
        return Object.values(competitions).filter((c) => c.owner === user.id);
    }, [competitions, user]);

    const navigate = useNavigate();
    const wide = usePaneLayout();
    const postPhotoDestination = heroConfig?.competition
        ? () => navigate(`/competition/${heroConfig.competition}?tab=feed`)
        : () => window.dispatchEvent(new Event("wc:open-log"));

    return (
        <PageWrapper>
            {isLoading ? (
                <div className="container mx-auto max-w-3xl space-y-4 p-4 md:max-w-6xl" role="status" aria-label="Loading">
                    <SkeletonCard height="h-56"/>
                    <div className="grid gap-4 md:grid-cols-2">
                        <SkeletonCard height="h-40"/>
                        <SkeletonCard height="h-40"/>
                    </div>
                </div>
            ) : (
                <>
                    {!wide && (
                    <CoachHero persona={heroPersona} config={heroConfig} message={latestMessage}
                               briefing={todayBriefing}
                               ownedCompetitions={ownedCompetitions}
                               mood={heroConfig?.mood}
                               lastOwnActivityId={lastOwnActivityId}
                               meId={user?.id}/>
                    )}
                    <div className={"container mx-auto p-4 " + (wide ? "max-w-5xl" : "max-w-3xl")}>
                        {wide ? (
                            <div className="grid grid-cols-2 items-start gap-4 stagger-in">
                                <div className="flex flex-col gap-4 stagger-in">
                                    <CoachHero persona={heroPersona} config={heroConfig} message={latestMessage}
                                               briefing={todayBriefing}
                                               ownedCompetitions={ownedCompetitions}
                                               mood={heroConfig?.mood}
                                               lastOwnActivityId={lastOwnActivityId}
                                               meId={user?.id}/>
                                    {heroConfig && <CoachHandover configId={heroConfig.id} enabled={heroConfig.enabled}/>}
                                </div>
                                <div className="flex flex-col gap-4 stagger-in">
                                    <CoachVoteBox configs={configs} preferredConfigId={heroConfig?.id}/>
                                    {mediaReady && <HallOfRoasts cards={hall} onPostPhoto={postPhotoDestination}/>}
                                    <PushOptInCard/>
                                </div>
                            </div>
                        ) : (
                            <div className="flex flex-col gap-4 stagger-in">
                                {heroConfig && <CoachHandover configId={heroConfig.id} enabled={heroConfig.enabled}/>}
                                <CoachVoteBox configs={configs} preferredConfigId={heroConfig?.id}/>
                                {mediaReady && <HallOfRoasts cards={hall} onPostPhoto={postPhotoDestination}/>}
                                <PushOptInCard/>
                            </div>
                        )}
                    </div>
                </>
            )}
        </PageWrapper>
    );
}

export default CoachPage;
