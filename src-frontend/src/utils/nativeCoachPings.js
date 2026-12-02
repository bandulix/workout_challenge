import {LocalNotifications} from "@capacitor/local-notifications";
import {isNativeApp} from "./platform";
import {ensureFreshAccessToken} from "./authTokens";
import {onAppResume} from "./appLifecycle";
import {categoryForCoachKind, pushCategoryOn} from "./pushCategories";

// Coach pings in the Android app. Web Push (VAPID) does not work inside
// an Android WebView, so the native app drives pings itself: it polls
// the coach feed (the backend talks to it anyway) and raises a real
// Android notification when a new coach message arrives. No server
// changes, no Firebase - local notifications only.
//
// Semantics:
//   - baseline on first run (no spam about history),
//   - only coach-authored kinds (activity comment, random group push,
//     quiet-day nudge, reply reaction) - never own replies or admin
//     test messages,
//   - silent without notification permission or when logged out.
const LAST_KEY = "wc_last_coach_msg_id";
const POLL_MS = 90000;
const NOTIFY_KINDS = new Set(["activity", "push", "nudge", "reaction", "handover", "echo", "claim", "war", "skiweek"]);

export function isEligibleCoachKind(kind) {
    return NOTIFY_KINDS.has(kind);
}
// One Android notification slot so a overlapping poll replaces instead
// of stacking two banners. Capacitor ids are int32.
const NOTIFY_ID = 71001;
// Separate slot so a morning order does not replace a coach ping.
const READINESS_NOTIFY_ID = 71002;

async function maybeMorningOrder() {
    return;
    try {
        const {store} = await import("./store");
        const {readinessApi} = await import("./reducers/readinessSlice");
        const data = await store.dispatch(
            readinessApi.endpoints.getReadinessToday.initiate(undefined, {forceRefetch: true}),
        ).unwrap();
        const notice = data?.morning_notice;
        if (!notice?.id) return;
        const key = `wc_readiness_notice:${notice.id}`;
        if (localStorage.getItem(key)) return;
        if (pushCategoryOn("coach")) {
            await LocalNotifications.schedule({
                notifications: [{
                    id: READINESS_NOTIFY_ID,
                    title: notice.title || "Order of the Day",
                    body: notice.body || "",
                    extra: {url: notice.url || "/"},
                }],
            });
        }
        localStorage.setItem(key, "1");
        await store.dispatch(readinessApi.endpoints.ackReadinessNotice.initiate()).unwrap();
    } catch {
        // Readiness must not take down the coach ping loop.
    }
}

async function fetchLatestCoachMessage() {
    const status = await ensureFreshAccessToken();
    if (status === "dead" || status === "none") return null;
    // Go through the RTK layer (shared reauth + cache) instead of a raw
    // fetch - the feed polls the same endpoint on its own copy otherwise.
    const {store} = await import("./store");
    const {drillInstructorApi} = await import("./reducers/drillInstructorSlice");
    let roots;
    try {
        const data = await store.dispatch(
            drillInstructorApi.endpoints.getDrillMessages.initiate(
                {limit: 10},
                {forceRefetch: true},
            )
        ).unwrap();
        roots = data?.results || [];
    } catch {
        return null; // offline / server error - next tick retries
    }

    // Candidates: coach-authored roots plus coach reactions and (for
    // native) participant replies on your post / @mentions.
    let latest = null;
    for (const root of roots) {
        if (isEligibleCoachKind(root.kind) && (!latest || root.id > latest.id)) {
            latest = {
                ...root,
                _url: feedUrl(root),
            };
        }
        for (const reply of root.replies || []) {
            const merged = {
                ...reply,
                persona_name: root.persona_name,
                competition_name: root.competition_name,
                competition_id: root.competition_id,
                parent_id: root.id,
                workout_user_id: root.workout_user_id,
                _url: feedUrl({...reply, competition_id: root.competition_id, parent_id: root.id}),
            };
            if (reply.is_coach && (!latest || reply.id > latest.id)) latest = merged;
            if (!reply.is_coach && (!latest || reply.id > latest.id)) latest = {...merged, _social: true};
        }
    }
    return latest;
}

async function ensurePermission() {
    const current = await LocalNotifications.checkPermissions();
    if (current.display === "granted") return true;
    const requested = await LocalNotifications.requestPermissions();
    return requested.display === "granted";
}

function feedUrl(message) {
    const rootId = message.parent_id || message.id;
    const cid = message.competition_id;
    if (!cid) return "/coach";
    return `/competition/${cid}?tab=feed&reply=${rootId}`;
}

function mentionsName(body, firstName) {
    if (!body || !firstName) return false;
    const needle = firstName.trim().toLowerCase();
    return new RegExp(`@${needle}\\b`, "i").test(body);
}

const DUEL_NOTIFY_ID = 71002;
const DUEL_SEEN_KEY = "wc_duel_ping_seen";

export function startDuelPings() {
    // Duels are gone. Keep the export so older callers do not throw.
    return () => {};
    if (!isNativeApp()) return () => {};

    let stopped = false;
    let timer = null;
    let inflight = false;

    async function tick() {
        if (stopped || inflight) return;
        inflight = true;
        try {
            if (await ensurePermission()) {
                const {store} = await import("./store");
                const {duelsApi} = await import("./reducers/duelsSlice");
                const data = await store.dispatch(
                    duelsApi.endpoints.getDuelPings.initiate(undefined, {forceRefetch: true}),
                ).unwrap();
                const rows = data?.results || [];
                const seen = new Set(String(localStorage.getItem(DUEL_SEEN_KEY) || "").split(",").filter(Boolean));
                const fresh = rows.filter((row) => row?.id != null && !seen.has(String(row.id)));
                if (fresh.length) {
                    if (pushCategoryOn("duels")) {
                        const newest = fresh[fresh.length - 1];
                        await LocalNotifications.schedule({
                            notifications: [{
                                id: DUEL_NOTIFY_ID,
                                title: newest.title || "Duel",
                                body: newest.body || "",
                                extra: {url: newest.url || "/dashboard"},
                            }],
                        });
                    }
                    const ids = fresh.map((row) => row.id);
                    await store.dispatch(duelsApi.endpoints.markDuelPingsSeen.initiate(ids)).unwrap();
                    const next = [...seen, ...ids.map(String)].slice(-40);
                    localStorage.setItem(DUEL_SEEN_KEY, next.join(","));
                }
            }
        } catch (e) {
            // Offline or logged out. The next tick retries.
        } finally {
            inflight = false;
            if (!stopped) {
                if (timer) clearTimeout(timer);
                timer = setTimeout(tick, POLL_MS);
            }
        }
    }

    timer = setTimeout(tick, 12000);
    const stopResume = onAppResume(() => {
        if (stopped) return;
        if (timer) clearTimeout(timer);
        tick();
    });
    return () => {
        stopped = true;
        if (timer) clearTimeout(timer);
        stopResume();
    };
}

export function startNativeCoachPings(user) {
    if (!isNativeApp()) return () => {};

    let stopped = false;
    let timer = null;
    let inflight = false;
    let clickHandle = null;
    LocalNotifications.addListener("localNotificationActionPerformed", (action) => {
        const url = action?.notification?.extra?.url;
        if (url && typeof url === "string" && url.startsWith("/")) {
            window.dispatchEvent(new CustomEvent("wc-open", {detail: url}));
        }
    }).then((h) => { clickHandle = h; }).catch(() => {});

    async function tick() {
        if (stopped || inflight) return;
        inflight = true;
        try {
            if (await ensurePermission()) {
                await maybeMorningOrder();
                const latest = await fetchLatestCoachMessage();
                if (latest) {
                    const lastSeen = parseInt(localStorage.getItem(LAST_KEY) || "0", 10) || 0;
                    if (lastSeen === 0) {
                        // First run: remember the newest message, notify
                        // only about what arrives AFTER it.
                        localStorage.setItem(LAST_KEY, String(latest.id));
                    } else if (latest.id > lastSeen) {
                        localStorage.setItem(LAST_KEY, String(latest.id));
                        const social = latest._social;
                        const ownReply = user?.id && latest.author_id === user.id;
                        const mine = user?.id && latest.workout_user_id === user.id;
                        const tagged = mentionsName(latest.body, user?.first_name);
                        if (social && (ownReply || (!mine && !tagged))) {
                            // Someone else's reply that is not an @mention of you.
                        } else if (pushCategoryOn(social ? "coach" : categoryForCoachKind(latest.kind))) {
                            const title = social
                                ? (tagged ? "You were mentioned" : "New comment on your post")
                                : (latest.persona_name
                                    ? `${latest.persona_name}${latest.competition_name ? " · " + latest.competition_name : ""}`
                                    : "Your coach");
                            await LocalNotifications.schedule({
                                notifications: [{
                                    id: NOTIFY_ID,
                                    title,
                                    body: latest.body || "",
                                    extra: {url: latest._url || "/coach"},
                                }],
                            });
                        }
                    }
                }
            }
        } catch (e) {
            // Offline / logged out / plugin missing - next tick retries.
        } finally {
            inflight = false;
            if (!stopped) {
                if (timer) clearTimeout(timer);
                timer = setTimeout(tick, POLL_MS);
            }
        }
    }

    // Let the login settle before the first poll (and permission prompt).
    timer = setTimeout(tick, 10000);
    const stopResume = onAppResume(() => {
        if (stopped) return;
        if (timer) clearTimeout(timer);
        tick();
    });
    return () => {
        stopped = true;
        if (timer) clearTimeout(timer);
        stopResume();
        clickHandle?.remove?.();
    };
}
