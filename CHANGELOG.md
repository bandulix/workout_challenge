# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Removed
- **Order of the Day and the readiness score card.** The 0–100 card, the daily order, its bonus toggle, and its morning/evening jobs are gone. Stored readiness rows stay in the database.
- **Duels.** Head-to-head invites, "Duel them", duel pings, and `/duel/:id` are gone. `/duel/:id` opens Home. Duel rows stay in the database.
- **Slope photo, evening photo, hut postcard, and split card uploads.** The Après upload flows and their explanation copy are gone. Photos already stored stay readable in the Hall of Roasts. Sambuca +1/−1, yellow card, breath meter, and ski points stay.
- **Fresh selfie under the Sambuca champion.** The champion sheet no longer asks for a new selfie.

### Added
- **Sambuca crown on the leaderboard.** Yesterday's crown holders, including a tie, get a crown beside their name. Three resort days in a row (a missed day resets the streak) is platinum: a platinum badge instead of the crown, a varying platinum portrait on that day's crown post, and a platinum coach line. The streak is `crown_streak`.
- **Sambuca crown gallery.** A ski week shows the last three resort days of champions: date, every tied name, the portrait style, and the crown portrait from the feed post when one exists. A day with no portrait keeps the name and date. A day with no champion says so. Only members of that challenge are listed. `GET /api/competition/<id>/skiweek/crowns/`.
- **Skiwoche.** A challenge can be a ski week at an Alpine resort: a night-mountain countdown, snow from Open-Meteo, ski sports pinned in the log, optional elevation and runs, a Sambuca counter that scores separately, a shared daily crown, and a finale of weekly awards. The coach writes one short line per countdown beat, in the persona's reply language. Nothing in that copy tells anyone to drink more.
- **App-wide visual redesign.** Flat surfaces, a volt-only accent for you and earned moments, semantic readiness colours, and one ring component. Dark stays the only theme. The written spec is `docs/design-brief.md`.
- **Readiness-based Order of the Day.** A private 0–100 score (Green / Amber / Red) from the athlete's own sleep, HRV, resting heart rate, Garmin Body Battery / readiness / stress when those exist, recent training load, and an optional 1–5 morning check-in. Green pushes (or says beat the mark), Amber is technique, Red is recovery and still protects the streak — the persona phrases it, and a red day cannot become an all-out. Daily aggregates only, opt-in with delete, never on the leaderboard. Optional morning push respects quiet hours. The per-challenge "listened to the coach" bonus stays off unless the owner turns it on. Formula and sources: `docs/readiness.md`.
- **Duels.** Two athletes in the same challenge can agree a 3, 7, or 14 day head-to-head. Entry points are Close the Gap (“Duel them”), the athlete card, and the leaderboard row. The score is the existing capped points (all of them, minute goals, or one workout type) inside the window, so it matches the board. An optional forfeit is free text both agree on — the app records it and never moves money. Invites expire after 48 hours; a counter can change the duration or the forfeit. Two open duels per athlete, and a block for further invites. The live view has both tiles, the gap, a countdown, a daily chart, and coach commentary. Private pings (accepted, lead change, 24 hours left, result) use web push and the Android poll, follow the push opt-in and 07:00–22:00 quiet hours, and wait 20 minutes before repeating a lead ping. Workouts count when they start inside the window; a 6-hour grace after the end lets a late sync land, then the scores freeze. The postcard is shareable, the loser marks the forfeit paid and the winner confirms, and either athlete can send a rematch. Ties count. Losses stay with the two athletes unless both opt into a feed post, and the forfeit text stays private unless both make it public. Profiles show W-L-T. Dog tags: first duel, three wins, revenge, five-win streak. `settle_duels` (and the `duel_settle` beat, every 15 minutes) expires invites, freezes results, and sends the pings.
- **Expedition — the crew travels a shared route (Trail tab).** Every challenge can now be an expedition: the group's normalised points move one crew along a route whose landmarks are spread across the challenge dates, with the finale held for the last day. The Trail tab shows a themed vector map with every crew-mate's face on it, a stepper of landmarks (coach portrait tick marks show who guided each stage), a live "who moved the crew this week" crew view without ranks, and a shareable finale postcard. Progress and history survive coach changes; nothing is AI-generated map truth.
- **Expedition variety — themes, objectives, twists.** Routes rotate through five themes (Summit, Ocean crossing, Desert caravan, Space flight, Marathon relay), least-recently-used per organiser, and can run as an Expedition, a Rescue run (a storm front chases the crew; late landmarks keep the tick but lose the stamp), a Base camp (hold 60 % of the weekly ceiling to plant a tent) or a Treasure hunt (hidden landmarks revealed on arrival). Full interior weeks get one twist each — Storm/Rest week (cap ×1.5 / ×0.5), Rope week (points count only on days two crew-mates both moved) or a Shortcut vote (Ridge opens the next landmark three days early but costs +5 %; settles at week end or when everyone voted).
- **Owners pick the expedition.** The challenge form has *Expedition* on/off, the objective and the theme ("Surprise me" keeps the rotation). Settings lock once the route has started; a rematch keeps mode and objective but draws a fresh theme.
- **Close the Gap on Home.** Home leads with one named rival (or a pinned one, or your own goal when there is nobody to chase) and says in plain units what would narrow the gap — never a promise that one session guarantees a pass. Pin, or dismiss until tomorrow.
- **Season endings and rematches.** Finished challenges show a finale, get archived off Home, and offer a one-tap rematch with the same crew and a fresh window.
- **Private comeback bench.** When your week goes quieter than the last (or nothing for 7 days) a private note appears on Home — no target, rest counts. Under *Settings → Comeback* you can mute it, and opt in to let challenge-mates know you're open to a nudge: they see your first name only and can send a cheer, an easy-workout invite or a check-in, which you accept or ignore. Nothing about it is ever public.
- **Coach reads the whole thread.** Replies to a feed post now hand the coach the full conversation so far (newest 12 turns), so it answers the thread, not a single line.

### Changed
- **Snow report only before the ski week starts.** The Open-Meteo snow report, fresh-snow line, and snow sentences in the coach line stay on the countdown. Once the week is open, and after it ends, those are hidden on Home, the challenge page, share text, and coach lines.
- **Echo updates leave the feed.** New echo, claim, and immortal lines are not posted. Existing ones stay in the database and are left out of the feed. Activity comments and the Sambuca crown post stay. The `drill_instructor_echo_windows` beat is disabled. Migration `competition.0019_disable_echo_feed`.
- **Ski-week distance is downhill kilometres.** Today, yesterday, the piste board's `distance_km`, ski-week kilometre scoring, ski-week coach text, and legend-echo distance marks use the downhill length. The session total stays on `Workout.distance` for every other challenge. Imports store descent-segment lengths on `downhill_km` when a ski activity has more than one non-lift segment; otherwise that field matches the session distance. Migration `workouts.0007_workout_downhill_km`.
- **Reply chips removed.** The "Roast me" and "Plan tomorrow" buttons above the coach reply box are gone. A reply is still a free-text message, and the coach still comments on every workout and still edits a photo.
- **Season-first Home.** The trail is the first screen: your name, picture and the crew's route percentage above the route graphic, drawn straight on the gym-plate backdrop. Compete and Coach tops sit on the same backdrop with no painted box behind them. A one-time season poster introduces it.
- **Log in two taps.** The Log sheet replaces the seven-field form: a grid of your recent sports, duration chips, intensity pills, one Save button — date, kcal and distance behind *More*. A saved workout visibly leaves the dock and the trail redraws. Editing an existing workout keeps the full form.
- **Home in four beats.** Trail → your goal → this week and streak → latest workouts. The 30-day block and the 12/26-week bars moved behind *Stats* on the week card.
- **Coach as a character.** Mood is the colour of the portrait ring instead of a status chip; on-duty and "trained today" sit quietly under the name.
- **Leaderboard podium.** The top three stand on a podium with avatars and points; everyone else is a slim row. The per-row effort/distance text is gone.
- **Less green.** Volt now means two things only — the primary action and earned value (points, ranks, streaks, pace). Eyebrows, links, hovers, status pills, icons and card glows are neutral.
- **Plate buttons.** Action buttons are squared plates with a hard bottom edge that sinks on press, in sentence case: volt for the primary action, ink for secondary, outline for ghost. Chips and toggles keep their pills.
- **Trail tab Expedition box** uses the same glass card as every other box.
- **Photo = relic.** The always-on "+10P" camera is gone. The camera appears only when a photo has a purpose — planting or claiming an Echo, or a photo order — and says so before the picker opens. New flat photo points are no longer awarded; historical awards and board totals are untouched. An Echo without its photo by the deadline stays a personal mark but is not a visible relic.
- **The coach always answers a picture.** Every photo post gets a remix or, if the image model is unavailable, a spoken reaction now and a retry ladder (1 min / 4 min / 15 min) for the remix — never silence. Vision/edit capability probes are longer-lived and a dedicated image model is trusted without probing.
- **No more public shaming.** The dunce/last-place crowning and the generic daily coach chatter (inactivity nudges, random pep talks, briefings without an owner topic) are retired; the coach speaks when something happened. Positive comeback recognition stays.
- **Expedition header trimmed** to `Theme · N on the trail`; every explanation sits behind ⓘ.
- **Coach music removed.** The MIDI bed/mute toggle is gone; sound effects stay on.
- **Points are stored as exact two-decimal values** (no more float/Decimal mismatch rewriting every row on each recap) and shortening a challenge's end date now re-caps the affected weeks like extending it does.

### Fixed
- **Coach reactions and photo edits are back.** Saving the coach had been forcing `comment_on_activity` off since the Expedition cleanup, so a logged workout no longer got a coach line. An on-duty coach comments on every workout again (static line if the LLM key is missing). A photo on that workout still gets an AI image edit when an image model is configured, and the feed shows the upload and the edit together.
- **Coach config could be pointed at someone else's challenge.** A challenge owner could re-bind their coach configuration (own persona, system prompt, push toggles) onto any other challenge that had none. `competition` is immutable after creation and ownership is checked on the target.
- **Expedition crew faces were broken.** Avatars requested the protected picture endpoint without credentials (401 bursts); they now load through the authenticated image path.
- **Login lock-outs behind a reverse proxy.** nginx forwarded the proxy's own address, so all users shared one login/reset throttle bucket; the real client IP is now taken from `X-Forwarded-For` (trusted from loopback/private peers only).
- **Refresh cookie no longer set for the Android app** (it keeps the token in secure storage), and challenge join codes are no longer persisted to the browser's local storage.
- **Garmin two-step token bound to the account that started it** and burned on a wrong code; Health linking requires a verified e-mail; profile edits are rate-limited (e-mail enumeration).
- **Celery "already running" guard never matched** (short vs fully-qualified task names), so overlapping syncs/recaps were possible. Weekly e-mail dropped whole days from totals ≥ 24 h; the Echo mint prompt sent a literal `{athlete}`; expedition settings could read stale right after saving; team time series leaked other challenges' teams; provider-returned "edited" images are validated before they are stored; photo tasks got a time limit that fits the image pipeline.

### Security / operator notes
- Migrations: `competition` 0007–0011 (expedition tables, variety fields, existing campaigns become Summit, duels plus the `duel_settle` beat), `drill_instructor` 0032–0038 (MIDI removal, comeback bench, retired generic schedules, echo photo requirement, duel dog tags and the `duel` message kind). They run at container start.
- **Reverse proxy:** must send `X-Forwarded-For` and `X-Forwarded-Proto` and redirect 80→443 (nginx sends HSTS only on HTTPS now, `X-XSS-Protection: 0`, one consistent `X-Frame-Options`).
- Flower's basic-auth is passed via `FLOWER_BASIC_AUTH` in the environment (no longer visible in `ps`). New optional env: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CACHE_REDIS_URL`; Celery accepts JSON only. A loud warning is logged when `DEBUG=true` meets a non-local host.
- `pyjwt` 2.13 → 2.14. `garminconnect` stays at 0.3.2 (advisory concerns `dump()`-to-disk, which is never used). E-mail addresses are no longer written to logs.
- Backend lint gate: `ruff check .` in `src-backend` (config in `ruff.toml`). `scripts/launch_django.sh` removed; `scripts/dev_clean_db.sh` no longer deletes versioned migrations and asks first.

### Earlier unreleased changes
#### Fixed
- **Garmin linking works with two-step verification.** Garmin now forces an email/SMS code on many accounts (on watches with health features it can't be turned off), and linking always failed for those. After your password you can now enter the code Garmin sends you.
- **Gallery photo uploads no longer stall on the three dots.** HEIC picks (Samsung gallery) hung forever because the security policy blocked the converter's Web Worker. Blob workers are allowed again, and a stuck decode now ends in an error instead of endless dots.
- **Garmin / Health Connect / Strava linking works again behind a reverse proxy.** The TLS edge-hardening only trusted `X-Forwarded-Proto` from loopback peers, so a proxy reaching the container over a Docker bridge or LAN address was treated as cleartext and the link buttons refused with "Linking requires HTTPS". Private/LAN peers are trusted again; direct internet clients (public remote address) still can't spoof the header.

#### Changed
- **Shorter first feed.** The challenge feed now opens with the 10 newest posts (was 15); "Show more" pages further back as before.
- **Daily briefing takes your words 1:1.** The owner instruction for the coach's daily morning post is now passed to the AI verbatim — wording, format and length rules you write are the actual instruction (the coach still answers in its persona, keeps the running arc, and admits when it can't fetch live data). The settings field explains this and shows hints, e.g. how to have the coach sign with its name.
- **APK opens straight into the app.** A returning Android session no longer waits ~2s on the login screen for the token refresh — the app navigates immediately on a stored-session hint and refreshes in the background; an actually-expired session still bounces back to login.
- **Photos for five days, not one.** The camera button now hangs on every one of your activities for 5 days after it's posted (was: latest workout only), and the picture lands on exactly that workout. The backend enforces the same window (`DRILL_PHOTO_WINDOW_DAYS`, default 5).
- **Every picture gets the big-screen treatment.** Echo artwork, the coach's roast remixes, feed photos and images inside threads all open in the fullscreen viewer introduced for the Hall of Roasts: pinch/double-tap zoom, swipe between shots, swipe down to close, Stamp and Share right on the photo. The old sheet-style popups are gone.
- **All Echoes shows the relics, not just their names.** The "All" overview is now a tile grid with the artwork, status badge and the usual Share/Delete actions — and tapping the art opens the fullscreen viewer at that relic.

#### Fixed
- **"View photo" no longer covers the card.** The explicit viewer button on photo-backed activity cards sat absolutely over the athlete header; it now has its own row above the card content.
- **Fold/desktop menus landed at the bottom of the page.** On the left-rail layout, the Settings and Compete panels dropped to the end of the page because the glass style quietly overrode their anchoring; they now open next to the icon as intended.
- **"Model can't see pictures" on vision-capable models.** The capability probe sent a 1x1 test image, which xAI rejects as too small — the probe read that as "no vision" and hid photo posts for a day. The probe now uses a provider-safe 32x32 image, and a regression test guards the size.

#### Operator notes
- New optional env `DRILL_PHOTO_WINDOW_DAYS` (default 5).
- After deploying, the previously cached "no vision" verdict can survive up to 24h in Redis — clear the `drill-vision-capable:*` key (or flush the cache) once, then the next request re-probes with the fixed image.

## [0.62.0] - 2026-09-21

### Added
- **Fullscreen roast viewer.** Tapping a hall photo opens it edge-to-edge: pinch and double-tap to zoom, pan while zoomed, swipe sideways for the next roast, swipe down to close. Stamp and Share float on the photo — you can react without leaving the gallery.
- **Made for the Fold — and the desktop.** On the opened inner display, tablets and desktop, a vertical left rail (like Instagram/X) replaces the bottom dock, Competition shows feed and leaderboard side by side, and Coach and Home go two-column. The narrow cover screen keeps the one-column phone layout.
- **Training heatmap on Home.** A 26-week grid of your training days plus a 12-week volume strip — consistency is visible at a glance, rest days included.
- **Skeleton loading.** Leaderboards, stats and galleries show placeholders in the shape of the incoming content instead of a spinner — the page feels twice as fast.
- **Hall of Roasts, curated.** Six tiles now: the three freshest remixes and the three most-stamped, with "Show all" for the rest.

### Changed
- **A calmer, more expensive look.** One type scale (hero / pane title / caption), tabular numbers for stats, cards rise in a gentle stagger on page enter, and dialogs now float visibly above the page with deeper glass. All animations respect reduced-motion settings.
- **Empty states show your coach.** The hall's empty state greets you with your actual persona instead of a generic megaphone.

### Fixed
- **Competition page crash** ("Something went wrong") — a missing import took the whole page down.
- **Samsung gallery previews.** Photos picked from the gallery (HEIC) showed a red X even though the upload worked; they now decode and preview properly, and upload as lean 1600px JPEGs.
- **Section titles line up** when feed and leaderboard sit side by side.
- **Stat pills stay readable** in the two-pane dashboard column, and long coach names no longer wrap mid-word.

### Removed
- **Hot-or-not is gone.** The swipe box, its 24h countdown and the "next vote coming up" teaser are retired — stamps on the photos carry the verdict now. The speaker icon on the coach portrait went too (the sound toggle lives top-right).

### Operator notes
- No migrations. The workout summary endpoint gained a `days` map (26 weeks of per-day seconds) for the heatmap; the hall endpoint now carries `thread_id`/`thread_reacts` per card.
- APK build fixed: `<supports-screens>` must be a direct child of `<manifest>` — inside `<application>` it fails release resource linking.

## [0.61.0] - 2026-09-21

### Added
- **Foldable phones welcome.** Galaxy Z Fold/Flip-class devices get a resizable app window, fold/unfold without losing your place, and a dock that never hides under the hinge when the app spans both panes.
- **Your coach, your face — and your body.** Self-created coaches take a profile portrait plus up to three full-body photos; the roast/echo image edits use them as the body lock, so the coach keeps a real build and outfit under the locked face. (Built-in coaches keep their invented look.) Served members-only, like the portrait.
- **Daily briefing, your topic.** The challenge owner writes one line — "Snow level at Corviglia", "protein focus this week" — and the coach posts about it every morning in persona style. It continues the arc instead of repeating itself: day three without snow worries it more than day one. (The coach can't fetch live data and says so instead of inventing numbers.)
- **Echo drama, out loud.** Minting a relic and every takeover are now announced in the feed with the mark to beat, and both parties get a push — losing your relic is no longer something you notice by accident. A relic that survives **3 takeovers** turns immortal on the spot and crowns its planter; tiles show the "Survived N/3" progress, and a relic that changed hands is marked contested.

### Changed
- **Roasts got a personality transplant.** Calm personas celebrate instead of mocking; every roast gets a surreal twist (frozen time, wrong season, giant props — some LLM-invented per roast), must weave a real detail from your actual photo into the scene, and a per-challenge memory stops the coach from repeating a look it just used. Coaches keep one consistent invented full-body look across artworks.
- **One sport language for every source.** Garmin, Apple Health / Health Connect and Strava now normalize through a single shared table — the same session lands on the same sport type no matter the watch, so Echoes and goal groups work across sources. Garmin/Health "cardio" sessions finally count as cardio (HIIT) instead of "Other Workout". Unmapped types are logged instead of silently degrading.
- **Reactions are visible.** The gallery badge shows the reaction count instead of hot votes, and reaction chips show up to three faces of who reacted (no more hover to find out).
- **Echo personal bests count kilometres too.** Distance sports compare distance, so your longest ride ever mints even when it was also your fastest.

### Fixed
- **"Model can't see pictures" after an API key rotation.** The vision/edit capability cache now keys off the key's fingerprint, and only an HTTP 400 counts as a definitive "no" — transient errors retry after 5 minutes instead of hiding the feature for a day.

### Operator notes
- Migrations `0030` (persona body pictures) and `0031` (`daily_prompt`, `briefing` message kind, beat job) run on deploy; the daily briefing starts the next morning without touching celery config.
- A coach's invented body lives in Redis (`drill-coach-appearance:<id>`, 30 days) — clear that key after editing a persona's text, or uploads of real body photos simply supersede it.
- Upload privacy re-audited: every image/MIDI is served only through authenticated, member-scoped endpoints; `/media/` 404s everything, and the X-Accel location is internal-only.

## [0.60.0] - 2026-09-20

### Changed
- **Home numbers you can finally trust.** Lifetime totals, the 30-day summary and the week streak are computed on the server now — they used to count only the 40 newest loaded workouts, silently shortchanging active athletes.
- **Quieter, kinder feedback.** Saves and syncs confirm with a small toast instead of a popup you must dismiss; errors are human sentences instead of status-code soup; and every destructive action (deleting a workout, unlinking Strava/Garmin/Health, leaving or deleting a challenge) asks first.
- **One name for the coach.** The app said coach / Drill Instructor / roaster / persona — it's "Coach" everywhere now. The challenge's second tab is "Leaderboard", and challenges are called challenges.
- **Echoes explain themselves.** A new "How Echoes work" card, an empty state so the mechanic is visible before the first relic exists, and an "All echoes" list instead of the silent 3-tile cap.
- **The coach vote advertises itself.** Outside the 72-hour window a teaser counts down to when voting opens; the handover celebration now also shows on the Coach page where the voting happens.
- **Dialogs behave.** Keyboard focus lands inside and returns to where you were, Escape closes only the topmost sheet, and closing a form with unsaved input asks before discarding it.
- **Smoother first paint and sign-in.** Pages show a spinner while loading instead of a blank flash, the login form appears instantly for logged-out visitors (returning sessions still skip it), and email/password fields use the right keyboards and password-manager hints.
- **Faster app.** The entry bundle is less than half its old size (modals load on demand), and the Home page stops polling each of your challenges separately — your ranks arrive with the challenge list.
- **Sync buttons actually re-sync.** The second tap used to be silently swallowed by a cache.

### Fixed
- **Workouts with a photo bonus can be deleted again** — that delete used to crash with a server error.
- **Fair points after edits.** Changing a workout recalculates its day/week caps with the full context — no more phantom cap room handing out extra points.
- **Challenge goals reject zero or nonsense targets** instead of breaking scoring for everyone.
- **The leaderboard forgets departed athletes immediately**, and your activity history reaches all the way back (load older activities until the very first one).
- **The register page no longer half-logs-you-in** on a failed signup, and remembers your place if you detour through it.

### Removed
- **Runtime config overrides are gone.** AI models, API keys, Strava, Health and SMTP are read from the deployment's `.env` only — what you set there is what runs. The in-app Admin page keeps just the points-factor editor. (Operator note: migration `0010` drops the old override columns; make sure `.env` carries your values before upgrading.)

### Operator notes
- Echo "war" leftovers are removed (dead model, admin, and the read-side lock); the season-end immortalization sweep keeps running as `immortalize_finished_echoes`.
- `--profile health` now requires `OW_SECRET_KEY` — Open Wearables no longer receives Django's `SECRET_KEY`. Generate one per `.env.example`.
- Gunicorn serves with threaded workers (Garmin's HTTP client can't freeze the event loop anymore); Strava/Garmin syncs run in Celery with race-safe cooldowns.
- `scripts/backup.sh` dumps Postgres + the data volume with retention — run it before every upgrade.
- Django's `/admin/` is now explicitly 404'd at the edge (it was never proxied); rate budgets are shared across worker processes via Redis; audit logs actually reach the container log (root handler at INFO).
- CI also gates on the frontend: `eslint` (hook rules) + `vitest`, and the component-test stack (jsdom) is wired up.

## [0.59.0] - 2026-09-12

### Changed
- **Echoes live on the workout card.** Plant or claim shows as a volt ribbon on that activity — no separate Echo/Claim posts. Crowns stack with a count on feed avatars and profiles. Echo art is the activity photo; the Echo camera is gone.
- **Hall of roasts stays on Coach** (not under Play), newest photos first.
- **Vote next week's coach** only appears in the last 72 hours before Monday 07:15 handover.
- **Share opens the phone share sheet** (messengers, etc.) instead of saving the picture. Maximized photos have a Share button too.

### Fixed
- **Trail Run vs Walk Echoes.** First flag is per sport family, so a Trail Run can plant a Run Echo even if a Walk Echo already exists. A run still cannot take a Walk relic.
- **Deleting an Echo drops the profile crown immediately.** Challenge owner, staff, and Django admin all go through the same delete path; User and Stats refetch so avatars stay in sync.
- **Coach mute control.** The portrait speaker is the only mute UI (no hint text). It matches the real on/off state; MIDI stops when muted.
- **Smoother challenge feed on phones.** Drop 40px glass blur and orbiting point sparks on touch, stop a duplicate message poll, and refresh only the feed when the coach posts.

## [0.58.0] - 2026-09-12

### Added
- **Roast afterglow.** A hall tile smolders for an hour after a Hot vote. The unique hottest roast wears a volt frame until another shot beats it.
- **Echoes on the feed.** Live relics sit in a three-tile strip on the challenge feed. Beat the mark in the same sport and you take it — no war button. Trophies tab is gone.

### Changed
- **Coach is quieter to scan.** Hot or Not and the hall sit under a Play fold. Vote and hall show three tiles plus Show all (no nested scroll). Hall is hottest-first again. Portrait wash stays on Coach only, without kenburns. Challenge header uses Ends date / Last day / Ended, a Goals chip, and Leave away from Invite. Sound defaults off on the APK.
- **Compete goes to the last challenge** you opened. Tap it again on that challenge to open the selector.
- **Mute lives on the coach portrait** (speaker badge) so the top chips stay on one line on a phone.

### Fixed
- **Coach MIDI on the Android APK.** The bed is fetched with native HTTP (same as profile pictures), not WebView `fetch` which CORS-blocks `https://localhost`. The first tap anywhere in the app unlocks audio so the bed can start without a second click. Roasters can preview before save.
- **What's new** is five athlete bullets from this release and Got it on the APK — no leftover operator notes, no Download.

## [0.57.0] - 2026-09-11

### Added
- **Days left on the challenge header** — the title bar shows how many calendar days remain until the inclusive end date (`Last day` / `Ended` when it is due or past).
- **Blurred coach portrait wash** on the Coach hero card — the on-duty face fills the top box as a slow kenburns ghost, tinted with the persona colour. Home’s welcome box does the same with the athlete’s profile picture when they have one.

### Changed
- **Weekly coach vote is easier to scan.** Candidates sort by most votes, then newest custom coaches, with stock last. Six show at a time; scroll for the rest. Your current pick stays in view.
- **Hall of roasts matches that grid** — newest remixed photos first, six on screen, scroll for more. Hot votes show as a heart stack on each shot.
- **Coach MIDI lives on the coach**, not the challenge. Upload or remove the looping bed in the persona’s general settings (Roasters). Existing challenge MIDI files are copied onto that coach.

## [0.56.0] - 2026-09-11

### Added
- **Optional coach sounds** (on by default). Stamps, roast Hot/Nope, Echo plant/claim/war, a locked-in coach vote, a revealed photo roast, and a full activity ring each play a short sting from [Kenney Interface Sounds](https://kenney.nl/assets/interface-sounds) (CC0). Mute on Coach or in Account settings.
- **Coach MIDI bed.** Challenge owners can upload a `.mid` on the Drill Instructor config ([BitMidi](https://bitmidi.com/) for browsing files). It loops across the app while that coach is on duty, rendered with [GeneralUser GS](https://www.schristiancollins.com/generaluser) + FluidSynth. The Sound toggle mutes it too. Uploaded MIDI is private (login required; never a public `/media/` URL).

### Changed
- **Coach mood and the portrait activity ring both use today** (the site timezone calendar day), not a rolling 24h / 48h window.

### Fixed
- **New coach box hides after 24 hours**, not two days, after a vote handover or a manual coach pick.
- **Weekly coach vote lists every coach in the group again** — built-ins plus custom roasters from the owner and participants, not only stock / released coaches.

## [0.55.0] - 2026-09-07

### Added
- **Share a picture, not just text.** Echo and roast share builds a card with the remixed image and caption (or saves the JPEG if the phone cannot attach files). (#10)
- **Swipe through Hall of Roasts.** Open a roast and swipe (or use the arrows) to the next one; captions are no longer cut off. (#11)
- **Comment and @mention pings.** A reply on your post, or a unique @FirstName mention, sends a push that opens that thread. (#12)
- **Push tap opens the post.** Coach pings deep-link to the challenge feed card instead of Home. (#15)
- **Release or hand off a custom coach.** Teammates can pick a released coach for their own challenges, or you can transfer ownership. (#16)
- **Outdated Android APKs only show the download.** If the installed build is older than the APK the server is publishing (`/download/apk-version.json`), the app does not load — just *Download update* (install over the top keeps login). Applies from this APK onward; earlier builds still have the dismissible Home banner until they update once.

### Security
- **Cookie refresh never returns the JWT in JSON**, even if the client spoofs `X-WC-Client: native`. Token obtain/refresh/logout reject cross-site HTML form posts. Logout `Set-Cookie` now matches `Secure`/`SameSite`. Outstanding refresh rows store a SHA-256 digest, not the live token.
- **Changing email requires the current password** and blacklists outstanding refresh tokens (same as a password change).
- **First-user admin promotion holds the SiteSettings lock through INSERT**, so two parallel signups on an empty database cannot both become superuser.
- **Health link is on the HTTPS gate** (with Garmin/Strava). nginx forwards the incoming `X-Forwarded-Proto` instead of overwriting it with `$scheme`.
- **Join codes are unguessable and owner-only.** New codes are 16-character CSPRNG values (no name/owner prefix). Members no longer see `join_code` on `GET /api/competition/`; owners can `POST …/rotate_join_code/`.
- **Feed no longer leaks `workout__strava_id` when follow is off.**
- **`POST /api/join/team/` 404s** for teams/users outside the caller’s competitions instead of enumerating ids.
- **Site Settings secrets and the VAPID private key are encrypted at rest.** LLM API key, Strava client secret, SMTP password, and Health developer password are Fernet-encrypted in Postgres (same key material as Garmin/Strava OAuth tokens). Auto-written `data/vapid.json` stores an encrypted private key (`0600`). Prefer pinning `VAPID_*` via env in production. After upgrading from plaintext storage, **rotate** any secrets that lived in old DB dumps or volume backups — see [docs/security-secrets-and-backups.md](docs/security-secrets-and-backups.md). (#29)
- **Default bind is loopback.** `APP_BIND` defaults to `127.0.0.1` — put a TLS-terminating reverse proxy in front. Set `APP_BIND=0.0.0.0` only on a trusted LAN. Garmin/Strava link routes refuse cleartext HTTP unless `DEBUG` is on. (#30)
- **Flower / Open Wearables admin / Health developer passwords must differ from `SECRET_KEY`.** Compose requires `FLOWER_PASSWORD` (and `OW_ADMIN_PASSWORD` with `--profile health`); production Django refuses to boot if they match. (#30)
- **Release APK builds fail without real signing.** No silent debug-keystore fallback for `assembleRelease` — use `~/.gradle/workout-signing.properties` or `ANDROID_KEYSTORE_*` secrets. (#30)
- **postcss-selector-parser 7.1.6 / 6.1.4** close a CPU-exhaustion bug and CVE-2026-9358 in the CSS pipeline. (#13)

### Changed
- **⚠️ BREAKING — web refresh tokens are httpOnly cookies only.** The browser no longer keeps a refresh JWT in JS storage; JSON login/refresh responses omit `refresh` unless the client sends `X-WC-Client: native` (Android APK). After this deploy, **web users may need to sign in again** once. The service worker never caches `/api/` (network-only), so stale auth responses cannot stick in the SW cache. (#33, supersedes #31)
- **APK update check no longer hides a same-day release.** A passing check still skips the *Checking for an update* splash, but the app re-fetches `/download/apk-version.json` on every start, resume, and every 15 minutes. If the server published a newer APK, the download screen appears immediately. (The old 24h cache skipped the *network*, so an install that opened the app this morning never saw this afternoon's APK.)
- **What's new on the Android app offers Download update**, not Reload (Reload cannot replace a bundled APK).
- **Photo roast keeps the coach's world, the coach's face, and the workout stats — and surprises on everything else.** Each roast picks a different look (photoreal photograph, movie still, graphic novel, oil painting, anime keyframe, night-rain, 1970s film, and more) plus a random camera and stats prop. Echo art stays the splashy movie-poster treatment. Self-added coaches still use their description as the world (stock artwork is only an icon); built-ins keep their named stages. Stats stay a physical object in the shot.
- **Coach face in a roast is the profile picture.** xAI multi-image edits now send the portrait as `images` (the old `image: [… ]` body 400'd and the retry dropped the face). Face-lock wording names `<IMAGE_1>`. If a portrait exists, we no longer retry without it.
- **Feed is the last 15 posts**, then Show more. The “last 10 plus every pictured workout” dump is gone. Photo replies sit behind the reply button again — they no longer open themselves.
- **Coach page no longer repeats your last workout** under the latest post. The on-duty card is only the newest line.
- **Dock coach glow and label use that coach’s accent**, not always volt.
- **Hall of Roasts, next-week’s vote, and Order of the Day** sit on the gym plate like the feed: hairline titles, independent glass cards (no wrapping pane, no gold frames). Your pick uses that coach’s accent ring.
- **Feed loads faster, especially in the APK.** The messages API is paginated (old clients that omit `limit` still get a list). Card pictures are 800px JPEGs with a private 24h cache and ETag; avatars are 256px. The Android app stores them on disk instead of re-downloading as base64. First paint uses the last 15 posts and no longer waits on the season points feed. Board/Trophies and Hall of Roasts mount when you open them. Polling only refreshes page 1. nginx gzips JSON. Challenge goal bars still count the whole day/week/month, not just the 15 visible posts. Tapping a card photo opens the original, not the 800px JPEG.
- **Closed registration no longer auto-promotes the first signup to admin.** Set `REGISTRATION_TOKEN` and use `createsuperuser` or `promotetostaff`. Open registration (token unset) still makes the first account the operator; two concurrent first signups can no longer both become superuser.
- **Home rank chips use a tiny summary** instead of the full season stats snapshot. Challenge Feed no longer polls the board payload. Latest workouts on Home show at most 40 rows.
- **Django REST framework 3.17.2** (from 3.16.1). `request.data` respects `DATA_UPLOAD_MAX_MEMORY_SIZE`; AdminRenderer no longer leaks GET-protected data on a validation error. (#14)

### Fixed
- **Join / date-extend scoring skips Steps** when `count_steps_as_walks` is off (same as a live log). Changing a workout’s start or sport type now adds/removes Points for the competitions it moved into or out of.
- **Photo +10 / Order +5 cannot double on Postgres** (`NULL` is no longer distinct in the unique constraint).
- **Steps restamp, coach arcade, and the leaderboard “today”** use the site timezone, not UTC / process local date.
- **Photo-proof Order +5** lands on a same-day workout, not yesterday’s parent.
- **Echo wars can run in two challenges at once**; the old global unique on `challenger` is gone.
- **@mentions match Unicode names and unique usernames**; two people named Alex no longer notify nobody. Photo captions also ping.
- **Android login sends `X-WC-Client: native`** on RTK Query, so the APK receives a refresh JWT. Cold start last-path no longer waits on `localStorage.refresh_token`.
- **Tapping a push on an already-open PWA keeps you signed in.** The service worker `postMessage`s the tab instead of `navigate()` (which dropped the in-memory access JWT). Deep links also register during the APK update gate.
- **A duplicate import now stamps the other provider’s id** on the existing workout instead of dropping the match.
- **New coach box follows a manual coach change too**, and only stays up for two days after the switch (vote or picker), not the whole weekly term. (#32)
- **Strava stamps `strava_last_synced_at` after every successful sync**, including the initial 43-day backfill. (#24)
- **Feed Order ribbon uses the local calendar day** of the workout start, not the UTC date. (#25)
- **Password change via the user API requires the current password** and blacklists outstanding refresh tokens. (#26)
- **Unlinking Garmin or Health blacklists JWTs**, matching Strava unlink. (#27)
- **Echo mint serializes the live-cap check** so concurrent workers cannot exceed `MAX_LIVE_ECHOES`; Garmin sync uses `timezone.localdate()`. (#28)
- **Scrolling no longer drags the gym backdrop.** The Ken Burns zoom stays; the photo no longer pans up or recrops when the page (or the phone's URL bar) moves.
- **CrowdSec still 24h-banned iPhones opening the coach vote.** The ballot paints every coach portrait at once. Teammate-made coaches (and coaches with no file) answered `404` on `/api/drill-instructor/persona/<id>/picture/?size=avatar` — six distinct 404s is `http-probing`. Picture GETs that cannot send bytes now return `204`; nginx X-Accel misses do too. Teammates can load each other's custom coach faces. Same 204 for user / feed / Echo pictures with no file.
- **Old Android APKs never saw that an update was required.** `/download/apk-version.json` was served with `Content-Disposition: attachment` (meant for the APK file). The WebView download listener swallowed that fetch, so both the Home banner (pre-0.49) and the force-update screen (0.49+) failed open and the app loaded as usual. The JSON is now a normal CORS response; the APK file stays an attachment. New builds also read `/api/apk-version/` if the file is missing.
- **CrowdSec `http-probing` still 24h-banned a visit after the thumb chmod.** nginx is not the `app` user: original uploads (lightbox, failed thumbs) could stay `0600`, `thumbs/` could stay `0700`, and a missing file was nginx `404`. Six distinct `/picture/` 4xx in a couple of seconds is the ban. Picture GETs now chmod the file *and* parent dirs, chmod the tempfile before `replace` so dest is never `0600`, stream from Django if nginx still could not read, and answer `204` (not `404`) when the bytes are gone. The client treats `204` as no image and does not refetch 400/403/404 on every remount. Files stay private: `/media/` and `/protected-media/` 404 for the internet; bytes only go out through `/api/…/picture/` after a JWT.
- **Coach portraits missing in the APK.** The Android disk cache serves pictures as `https://localhost/_capacitor_file_/…`. User avatars and feed photos use that URL as-is; coach portraits ran it through `safeImageSrc`, which only allowed `blob:`, `data:image/`, and relative paths, so the face stayed empty. The whitelist now accepts Capacitor local-file URLs.
- **Swiping Feed → Board crashed until you tapped Board.** The gesture mounts Board while `?tab=` is still Feed, so the stats query stayed skipped and the leaderboard read `undefined`. Tapping the tab started the fetch (and then swipe worked from cache). The swipe now peeks stats during the drag and the board waits for the payload.
- **Avatar and card JPEGs 403'd in production** (`tempfile.mkstemp` writes `0600`; nginx is not the `app` user). Six distinct `/picture/?size=avatar` 403s in two seconds is CrowdSec `http-probing` — a 24h ban for opening the Android app. Thumbs are now `0644`, existing files are chmod'd on container start, and nginx is in group `app`.
- **Replies and stamps show up immediately** instead of sitting behind a stale 20s message list. They no longer rebuild the season points snapshot — that refreshes when a workout actually changes scores.
- **Card JPEGs no longer share one `.tmp.jpg`.** Each thumb writes its own tempfile and keeps at most 200 on disk.
- **Re-uploading a portrait busts the picture** in the browser and on the APK disk cache (ETag revalidation, not `force-cache`). Logout and a 401 also clear the native cache.
- **Login/join throttles are per client behind nginx**, not one global bucket that could lock the whole site.
- **Push subscriptions cannot point at an attacker URL.** Signup no longer says an email is already taken. Display names that collide get a suffix. Only a participant can take over a challenge. Workout kcal/km/steps have sanity caps. Coach error text is owner/staff only. APK downloads must match the configured server. `/download/` keeps security headers; join and OAuth codes are redacted in nginx access logs.

## [0.48.0] - 2026-08-28

### Added
- **Confirm your email before any other mail.** Signup sends a short confirmation link, not the welcome. Welcome, weekly, board, and “log your workouts” wait until that link is clicked. Existing accounts stay confirmed. Changing your address sends a new link. Resend is on the yellow bar (own inbox, 10-minute cooldown).
- **Photo on an activity is +10P** — one picture per workout. The original lands as a feed answer on the activity; the coach's remixed poster is the activity-card backdrop and the hot-or-not card. The Photo button advertises +10P and disappears after upload.
- **Tap the points chip** for how that score was made: real minutes / kcal / km, the activity-type factor from Site Settings, each challenge goal (target, period, caps), Photo +10P, and Order +5P. Several goals add up (`25 + 10 + 5 = 40P`). If a cap fired: “Capped at 40P. You hit the daily limit of 60 active minutes.”
- **Leaderboard shows equalizer factors** for every athlete (`92% effort · 105% distance`), including team rows and the athlete card.
- **Your stamp comes off only on the profile-pic button** — tapping the emoji itself no longer unstamps you (hover / long-press still shows who voted).
- **Challenge owners can delete an Echo** — small trash on the card. Wars and art files go with it; holder counts refresh.
- **Daily order is +5P** — completing it credits five points on that workout. The green Order tag reads `+5P`. The points-chip popup lists Order next to the goals and Photo +10P.
- **Stamps on activities** — 14 cartoon locker-room stickers (WTF!, GOAT, Oof, Too cool, Lit, …). Icons sit next to the points chip. Stamp (next to Reply) becomes your photo after you pick one; tap the photo to take it off. One stamp per person. Hover or long-press an icon for names.
- **Echo Chamber events in the feed** — planting, war, claim, and immortal already posted a coach line. Adding art and a held defense now do too; pictured Echoes show the art on that card.

### Changed
- **Feed keeps the last 10 posts**, then only workouts that have a picture. The old 48-hour dump and “N older” toggle are gone.
- **Coach portrait ring matches the roaster** — the neon ring, activity ticks, and orbiting pips use that coach’s accent colour instead of always volt.
- **Pulldowns match the glass UI** — sport type, intensity, gender, teams, goals, and site-settings provider use a frost list with volt for the current choice instead of the OS-native menu.
- **Echo Chamber art first** — trophies with a picture sit above crown placeholders (power still ranks inside each group).
- **Coach pings are quieter** — one random pep talk per day (was 1–2), and two events a few seconds apart (workout comment + Echo, overlapping beat jobs, a late catch-up) collapse to a single lock-screen ping instead of buzzing twice.
- **Photo remix lives in the coach’s world** — the edit prompt reads the persona description as the setting (place, props, lighting), not a generic gym. Workout stats are baked into that world (TV, wall picture, tattoo, chalkboard, …), not a floating HUD.
- **More sport types** — Muay Thai, Boxing, Kickboxing, Martial Arts, plus Strava’s newer ones (Basketball, Volleyball, Cricket, Padel, Dance, Physical Therapy). Garmin and Health Connect map onto the same list; unknown types still become Other Workout.
- **Echo Chamber groups close sports** — road / gravel / mountain / indoor bikes share one Cycling trophy (e-bikes stay separate). Same idea for run variants, rowing, walk/snowshoe, combat, and ski. A gravel ride can claim a road-bike Echo.
- **Popups are glass sheets** — same frost as the dock, rounded and inset so the gym plate shows around them. The close X sits below the iOS PWA status menu (`safe-area` plus a little extra). Closing a popup restores the scroll position instead of jumping to the top.
- **All outbound mail matches the app** — ink canvas, volt buttons, “Your AI Drill Instructor” wordmark, fork source link. No leftover teal hero or upstream GitHub URL.
- **Dark theme only** — light mode, Match device, and the Settings theme cycle are gone. Night backdrops only; limestone (`-light`) plates removed.
- **Coach On duty shows the latest line and your last workout.** If the newest post is already yours, it is not duplicated. Same activity card as the feed (points chip, photo, backdrop).
- **Feed cards** — on-duty strip, one glass card per event, coach quote under the athlete, day hairlines. Board and Trophies use the same cards (no wrapping pane).
- **“How Points Work”** in the challenge header is gone; the chip popup replaced it.

### Fixed
- **Android app serving stale data** — Capacitor now follows the usual hybrid-app cache rules: no service worker inside the APK (it fought updates), WebView HTTP cache off for API GETs, live queries always revalidate on open / resume / reconnect (last snapshot still paints instantly), and app resume uses the native App plugin because the WebView often skips `visibilitychange`.
- **Activity photo used the original everywhere** — the upload is the feed answer; the AI-edited roast is the activity backdrop and the hot-or-not / Hall of Roasts card.
- **CI persona tests (404 vs 403)** — listing assigned custom coaches used a JOIN that hid built-in personas on PATCH/DELETE. Stock coaches 403 again; someone else’s custom coach stays 404.
- **Feed points leaked other competitions** — the chip summed every `Points` row on the workout. It now matches the Board (this challenge’s goals and awards only).
- **Goal editors showed `130.00`** which `type=number` rejected on save. Values display without trailing zeros.
- **APK cold start** landed on `/` with an empty cache. Last screen and a sanitized API snapshot restore immediately.
- **Uploaded images cannot be fetched as public files** — nginx already 404s `/media/`; Django now 404s it too. Custom coach portraits are only visible to the creator, staff, and people in a challenge that uses that coach. Picture responses stay `private, no-store` / `noindex`.

### Removed
- Light-theme selector, system theme matching, and the ten `-light` backdrop files.

## [0.45.0] - 2026-08-25

### Added
- **Daily action backdrops** — five volt-neon plates (snowboard, swim, gravel, studio, lift) rotate one per local calendar day. Dark mode and login use the night grade; light mode uses a brighter twin. The old gym-runners still is gone.
- **Coach 24h activity ring** — neon-green volt ring on the persona portrait, segmented by who trained in the last 24 hours (full/glowing vs sparse). Mood-based orbiting pips stay around it.
- **Coach message wheel** — last five coach lines in the hero bubble, with up/down and drag.
- **Overlay portal** — popups (roasts, info, athlete cards, forms) render on `document.body` so glass `backdrop-filter` no longer traps `position:fixed`.
- **Native camera vs gallery** — Android `takePhoto` / `chooseFromGallery` (FileProvider Pictures path). Web keeps a labelled capture input.

### Changed
- **Light mode glass** — limestone canvas (`#efece4`), white frost over the plate, darker secondary type and volt labels. Dark charcoal glass is unchanged. Dock sheen runs in both themes (quieter on dark).
- **Theme first launch is Match device** — `color-scheme: light dark` until the user picks Light or Dark. Android WebView follows the system night setting.
- **Coach is the default landing** (`/coach`). Challenge goals pull-down, quieter tabs, 48h feed, replies only on activity posts.
- **Create a challenge** from the Compete dock actually opens the challenge form.
- **Ken Burns plate** on every screen, including after login.
- **Popups** share one glass size/shape. Roaster cards sit in a multi-column grid. AI Drill Instructor settings use the same glass chrome.
- **Android status / WebView canvas** uses limestone in light and ink in night.

### Fixed
- **Popup freeze** when closing X / info / hall of roasts / activity rows — overlays were clipped inside frosted cards.
- **Login dock** no longer shows on `/login/` (trailing slash) or when logged out.
- **Camera button opened the gallery** on Android because FileProvider missed `Pictures/` and HTML `capture` was ignored.
- **Coach portrait animation** missing after the five-style experiment — mood orbit is back, with one calm default when there is no mood yet.

## [0.44.0] - 2026-08-24

### Added
- **Home latest workouts has “N older activities”** — same day-grouped history sheet as the challenge feed, instead of only the last 5.
- **Challenge opens on Feed** and swipes to Board and Trophies. The tab bar has chevrons, a sliding pill, and page dots so it reads as swipeable.
- **Echo art reminder** — if you hold an Echo without a picture, a popup asks you to add one (Camera or Gallery). Later dismisses that Echo until you upload.
- **Coach comments when someone declares war on an Echo** — persona-voiced announcement in Coach’s Corner (canned fallback if the LLM is down), labelled “Declared war”.
- **Public athlete card** — tap a leaderboard avatar for rank, week and trend, workout KPIs, dog tags and Echoes. No email or legal name.

### Changed
- **Challenge tabs are Feed / Board / Trophies** (Feed first).
- **Hall of Roasts is on the Coach page**, not on the challenge Trophies tab. The box shows the top 3; a “N more roasts” button opens the rest.
- **Dog tags are only on Home** (welcome box) and the Settings sheet — the extra Coach box is gone. Tapping a tag opens a short description of the achievement.
- **Light mode contrast** — leftover night-ink cards (coach hero, streak, pings, Echoes, orders, dog tags) now have light surfaces; borders and body text are darker on the olive canvas. Theme still defaults to the device setting; Settings cycles Match device → Light → Dark.
- **Gym photo behind the whole app** — login’s night plate in dark mode, a daylight twin of the same scene in light mode. Cards, modals and the dock are frosted glass over it. Primary actions stay solid volt; secondary buttons are glass pills.
- **Vote next week’s coach is on the Coach page** (below Hall of Roasts), not on the challenge Board. If you are in more than one coached challenge, a chip row picks which ballot you are voting on.
- **Coach’s Corner is the feed** — when the coach comments on a workout, the post shows the athlete’s picture, workout line, order ribbon and points. The separate Activity feed box is gone.
- **Leaderboard carries the week and the trend** — each row has a 7-day spark of that athlete; your row also shows this week’s bars and a cumulative spark vs the field. The separate This week and Trend boxes are gone.
- **Activity goals sit in the challenge info box** — slim progress rows for your targets, with Edit for the organizer. The extra Activity goals box on the Board is gone.
- **Configure is gone from Coach’s Corner** — owners still set up the coach from the challenge header.
- **The roaster lives under Settings**, not on the Coach page. Same create / manage / detail flow, opened from the Settings sheet.
- **Bottom nav “Me” is now Settings** — Account opens personal details and device links.
- **Settings and Compete grow out of the dock** — they pull up as the same glass capsule as the menu bar, not a separate sheet. Tap the tab again (or the dimmed canvas) to close.
- **Account is grouped** — Profile, Emails, Connected services (Strava / Garmin / Health), then save. Title is “Account”, not “Personal Setting”. Goal Equalizer, Help, and admin settings use the same type, cards and field chrome.
- **Dock is frostier** — stronger backdrop blur and a more opaque fill so page content does not show through. The active tab is a slim volt dash under the label instead of a green chip.
- **Coach “who moved” is an orbit** around the persona portrait. Lit hopping pips are athletes who trained; the caption reads “N of M trained last 48h”. Mood (Unleashed / Proud / …) is a chip next to On duty — the extra “coach is unleashed” line under the last message is gone.
- **Coach “Open the feed” is “Add a photo”** and only appears when the speech bubble is the coach commenting on *your* workout.
- **Coach’s Corner reply row** — camera, comment field and send sit on one 44px row. Picture replies show a live elapsed timer. A “N older messages” button expands the box past the latest 3.
- **Weekly coach vote stays after you pick** — the Coach-page ballot keeps showing tallies and your highlighted pick; tap another coach to change your vote until Monday.
- **Tied weekly coach votes are drawn at random** — previously a tie (including the sitting coach) always kept the incumbent, which looked like the vote never switched. No votes still keeps the current coach.
- **Echo art is splashier** — the remix now puts the holder and the coach together in an invented, persona-styled world (movie-poster energy, not a snapshot). Workout stats stay on the picture; the coach portrait is used as a face lock when there is one.
- **README screenshots recaptured** for the gym-glass UI (login, Home, Feed, Coach, and the social preview).

### Fixed
- **Echo art can only be set by the current holder** — staff used to get the camera button on every Echo and the API accepted their upload. Admins who do not hold the Echo no longer can.
- **Google Health Connect still not importing, and Re-Sync bringing in nothing** — tapping Sync only *scheduled* WorkManager, then the server polled Open Wearables immediately (still empty) and stamped `health_last_synced_at`, which locked both the hourly beat and the button for ~an hour. Re-Sync now waits for an in-process `syncNow()` upload, retries the OW list while ingest is queued, and the manual cooldown is 2 minutes. The Android plugin also pins the Google provider (the SDK worker defaulted to Samsung), calls the SDK foreground/background lifecycle hooks, and requests notification permission so the health foreground service can actually run.
- **Challenge tab bar `role="tablist"` was outside the tag** and leaked as text; swipe tabs now expose a real tablist.
- **Edit-photo affordance is hover-only** — the volt camera bubble is gone from Home, Settings, persona edit, and Echo art. Hover (or tap) the picture to change it.
- **Hot or Not is hidden** when there are no unrated roast pictures left to vote on.
- **Android status-bar strip** — the thin black band above the page was the splash/window color showing through the status-bar inset. The window, WebView and that inset now use the olive (or night) canvas, with a transparent status bar so the background reaches the top.
- **Echo art daily cap is atomic** (`cache.incr`); remix is skipped if the Echo changed hands after upload. Health Re-Sync stamps under a row lock so overlapping GETs cannot skip the 2-minute cooldown. Native Health Connect `daysBack` is clamped to 1–43.
- **A teammate could edit or delete another athlete’s account** — `GET/PATCH/DELETE /api/user/<id>/` skipped object permissions, so anyone in the same challenge could change a co-participant’s email, password or wipe the row. Object GET/PATCH/DELETE is now self-only; avatars of teammates still load. The public card uses the stats payload, not this endpoint.
- **Health identity was writable on the profile** — `health_user_id` and `health_last_synced_at` could be PATCHed, which would attach someone else’s Open Wearables user or skip the sync cooldown. Both are read-only; only the Health link/sync views write them.
- **Health host URLs reject credentials and non-http(s)** in Site Settings, the Android `HealthHost` check, and the WebView fetch path. A poisoned `localStorage` host is dropped when the server-provided public URL has a different origin.

## [0.42.0] - 2026-08-23

### Added
- **Echo Chamber art upload** — the current holder can add a photo on the Echo card (camera or gallery). The coach remixes it to match the Echo title and sport; the original stays if no image-edit model is configured.
- **Echo holder crown on avatars** — anyone holding a living or immortal Echo gets a small volt crown on their profile picture (Home, Me sheet, leaderboard).
- **Get started checklist on Home** — join/create a challenge, connect a device or log by hand, turn the coach on (owners). Hides when it's done.
- **HEIC/HEIF photos** from iPhone and Galaxy camera rolls (Pillow + `pillow-heif`, re-encoded to JPEG).

### Changed
- **Compete opens your running challenge** when you only have one; the picker appears when you have several.
- **Challenge page is Board / Feed / Trophies** instead of one long scroll. Coach conversation lives on Feed; Echoes and Hall of Roasts on Trophies.
- **Coach tab is the persona** (mood, roaster, pings). “Open the feed” goes to that challenge’s Feed.
- **Home is you** — the extra “My challenges” list is gone from Coach; Home still lists your challenges with your rank.
- **Wording is “challenge”** in the UI (join, create, invite, leave).
- **Apple-glass menu bar** — floating frosted capsule dock; Me/Compete sheets use the same material. Honours `prefers-reduced-motion`.
- **Dark mode is night charcoal, not olive** (`#0b0b0c` / `#141416`).
- **Garmin/Health hourly and manual sync look back 14 days** (was 3). First Health Connect catch-up on the phone is 43 days, matching Garmin’s initial import.

### Fixed
- **A broken Strava activity no longer blocks the rest of that user's import**; `elapsed_time` is used when `moving_time` is absent.
- **LLM roast-image URL fetch is SSRF-safe** (https, public DNS, redirect re-check, streamed size cap).
- **ALLOWED_HOSTS** uses hostname only (no `:port` from `HOSTS`).
- **Register throttle ignores spoofed `X-Forwarded-For`** unless the TCP peer is loopback nginx.
- **Celery task-status no longer echoes exception text**.
- **Logging a workout now refreshes the board and feed** (RTK `tagTypes` for Stats/Feed).
- **Leaderboard highlights you before you have logged** (`id` vs `workout__user__id`).
- **Activate the coach on a phone** no longer clips Create; Activate starts with Enabled on.
- **Android camera vs gallery** actually open the camera vs the library; HEIC/empty MIME is accepted and re-encoded to JPEG.
- **Profile picture on Android** uses the native camera/gallery prompt.

## [0.41.1] - 2026-08-23

### Fixed
- **CrowdSec `nginx-req-limit-exceeded` 24h-bans on a normal visit** — the service worker `cache.addAll()`'d 25 shell URLs in parallel on every install/update. Install now only precaches `/` + `/offline.html`. If you rate-limit a reverse proxy in front, allow about 25 r/s with burst 80.

## [0.40.0] - 2026-08-22

### Added
- **Legend Echoes** — standout workouts (relative PB, clutch overtake, mythic size, or the first flag of a challenge) are minted as living, claimable trophies in the Echo Chamber: remixed photo (when a Hall of Roasts poster exists), coach-voiced narrative, and a power rating. Undefeated Echoes sit on the challenge page and the coach keeps referencing them. Anyone in the group can declare war (7-day window, one active challenge per Echo); beating the metric claims the Echo, raises the bar to the new feat, grows the lineage, and the originator keeps Legacy status. Three failed claims — or the end of the competition — makes it Immortal and awards the Echo Immortal dog tag (claimants earn Echo Slayer). Season chronicle: Book of Echoes.

### Fixed
- **Login spinner never giving way to the app** — visiting `/login` deleted the access token and waited on a refresh with no timeout, so a slow or hung `/token/refresh/` left people on the loading bar; a 5s `localStorage` wait after password login threw uncaught and froze the spinner for good. The form now keeps a still-valid access token, caps silent refresh at 8s, always clears the loader, and a stale in-flight refresh can no longer wipe the tokens from a login that just finished.
- **Echo claims now move the bar** — a successful claim updates the Echo's metric, power and title to the winner's workout (the next challenger has to beat *that*), and a claiming workout cannot also plant a fresh Echo. Immortal Echoes close any open wars so they cannot be stolen after the season ends.
- **Echo wars cannot be won with a backdated import**, lapsed windows unlock on the next action (not only at 21:20), and a hung token refresh can no longer overwrite a login that just finished.

## [0.39.0] - 2026-08-22

### Added
- **Weekly coach vote in each challenge** — participants pick next week's Drill Instructor from the ballot (built-ins plus roasters created by people in that challenge). Votes tally Monday 07:15; the winner takes the megaphone, a handover line lands in Coach's Corner, and a live countdown shows how long they are on the clock. You can change your vote until the switch.
- **Anyone can create their own roaster** — custom Drill Instructor personas are no longer admin-only. Staff can add, edit and delete every roaster (including built-ins and other people's). Everyone else can only create, edit and delete the ones they made.

### Changed
- **The roaster sits above coach pings** on the Coach page, with a Create yours card and a Manage button for every user.
- **Hall of Roasts lives on the challenge page** — it is per-competition (top remixed photos of that challenge), not a global box on the Coach page.
- **Challenge activity feed shows the latest 5** — older workouts open in a day-grouped history sheet ("N older activities") instead of stretching the box.
- **Hot-or-not: one rating per picture per user** — a second swipe on the same roast is refused (409); already-rated cards drop out of the selection stack (the "judge them all again" replay is gone). Hall of Roasts still shows every card.

### Fixed
- **Health Connect workouts not importing on their own** — several breaks on the same path: the Android SDK only restores background sync after `configure(host)`, which ran solely at link time, so a process kill stopped Health Connect pushing to Open Wearables; launch restore now re-configures and always re-arms WorkManager (a stale `syncActive` flag used to skip the restart). The Celery worker never imported `custom_user.health` (autodiscover only loads `tasks.py`), so the hourly poll was unregistered even when the PeriodicTask row existed; `custom_user/tasks.py` now loads it, and the `health_sync` beat job is re-seeded if it was missing. The mapper also accepts Open Wearables' `start_datetime` / `end_datetime` aliases and follows nested `pagination.next_cursor`.

## [0.38.1] - 2026-08-22

### Fixed
- **Desktop menu bar sat on the centre-left** — `animate-nav-rise` uses `transform`, which overrode `md:-translate-x-1/2`, so the dock's left edge was at 50% of the viewport. The pill is now `md:mx-auto` inside a full-width wrapper.
- **Profile pictures 406'd** — avatar fetches sent `Accept: image/*`, which DRF's JSON renderer does not match, so every `/api/user/<id>/picture/` (and persona/photo-post pictures) returned Not Acceptable. The client no longer sends that Accept, and the picture endpoints accept any `Accept`.

## [0.38.0] - 2026-08-22

### Added
- **Coach arcade** — Order of the Day (morning sealed mission, ribbon on the feed, evening sigh at slackers), Dunce megaphone on last place until they log, Hall of Roasts (top 3 remixed photos of the running challenge), Coach mood (Proud / Watching / Disappointed / Unleashed from the last 48h), and permanent dog tags (First Blood, Ghost Killer, Photogenic, Never Missed Monday, Survived the Dunce).

### Changed
- **Nav, colour and motion actually show up** — the bottom bar is an ink dock with a volt hairline and glow; the active tab is a filled volt pill (not a grey icon tint); the coach face sits in a breathing lime halo. Light mode canvas is olive (`#dfe8c4`) instead of near-white, cards pick up a volt-tinted border, and dark pages get a lime wash at the top. The bar rises in, the login photo ken-burns, the coach ring breathes (honours `prefers-reduced-motion`).
- **Corporate mark is the volt lightning on ink everywhere** — favicon, PWA icons, Apple touch icon, Android launcher (was the Capacitor blue-X), adaptive icon background (was white/teal), and splash (was a white Capacitor logo). SVG favicons no longer show the old sky-blue trophy.
- **Login/welcome background is a new Imagine still** (night gym, volt neon) that stays on screen. The previous stock runner vanished after ~2s because a near-opaque ink overlay only applied once Tailwind loaded; the photo is now a real `<img>` with a light scrim, preloaded, and cached by the service worker.

### Fixed
- **Goal-edit rescore no longer flattens every activity to the same points** — changing a target/metric rewrote `points_raw` then left `points_capped` at that uncapped raw (or, after the 30s Celery throttle skipped the recap, applied daily/weekly caps in UTC day buckets and ISO week-without-year). Evening workouts on different local days shared one daily cap, so a whole-challenge recap slammed long activities into the same number. Raw scores are now recomputed per workout, caps are reapplied immediately in the site timezone, and week buckets include the ISO year. Already-flattened challenges: re-save the goal, or `python manage.py rescore_goals` (optionally `--competition ID`). Workouts that actually exceed the daily cap (default Exercise: 60 min) still tie at that cap — that is the cap, not this bug.
- **CrowdSec / fail2ban 401 bursts while using the app** — the access JWT lasted 5 minutes, then every poller *and* every avatar fetch hit `/api/` with a dead token at the same instant (8–20 × 401 in a second, which `http-auth-bf` / `http-generic-bf` treat as credential stuffing). The client now refreshes 60s before expiry (one shared `POST /token/refresh/`), picture fetches wait on that refresh and run at most 4 at a time, the Android OkHttp UA is no longer the default `okhttp/4.x`, the login screen no longer calls `GET /user/me/` unauthenticated, and the access token lifetime is 15 minutes.
- **Photos can only be attached to your own workout** — the camera used to post into the main coach feed or onto any thread. Pictures now always hang under your latest workout comment (the camera is on every thread, including posts that @-mention you); someone else's workout is never the parent.
- **Coach name no longer truncates on mobile**, and the challenge-page reply row (camera + input + send) stays on-screen instead of pushing the send button off the viewport.

## [0.37.0] - 2026-08-22

### Added
- **CI now runs the backend test suite before every release** — a new `test` job in `prod-deploy.yml` installs from the pinned lockfile and runs `manage.py test` on Python 3.12. Autotag / Docker / APK wait for it, so a red suite can no longer mint a GitHub Release. Open PRs run the same job (the workflow previously only fired on merge). The cap-math cases that lived as a `__main__` script in `point_recalc.py` are now Django tests, and `workouts` has an API test module (auth, isolation, duration/steps validators). Also: the empty `src-backend/__init__.py` is gone — unittest treated that folder as a package and imported the suite as `src-backend.competition.tests`, which crashed every app's models on `manage.py test`.
- **`site_settings` tests** for staff-only access, write-only secrets, and DB-over-env resolution.

### Changed
- **Visual pass so Home and Challenge match the Coach** — workout/competition lists are tappable cards (not tables); goal bars always show caps and use a volt fill; the activity feed is a timeline with profile pictures and tap-to-expand scoring; team rosters expand on tap; this-week chart leads with a points hero; empty states use the coach face; errors/loaders/modals/forms sit on ink + volt (no leftover bootstrap blue); What's New opens on three visual beats. README phone screenshots (and the social preview) recaptured to match.
- **Photo remix prompt is hardcoded** (the admin-editable Site Settings template is gone). A posted picture is edited into the coach's world (setting from the persona description), the coach appears in the scene with their profile-picture face locked when a portrait is uploaded, and the answered-to workout's stats are painted on the image.
- **Python dependencies are pinned** — `requirements.txt` is the abstract spec (Django 5.2 LTS; 4.2 extended support ended April 2026); `requirements.lock.txt` is the pip-compile lock. The Docker image and CI run Python 3.12.
- **Vite is 6.4.3** — patched 6.x (dev-server FS/WebSocket issues). Not the Dependabot jump to Vite 8, which is a separate major.
- **Releases are no longer minted on every merge to main** — push/PR only run the test job. Cut a release from Actions (`workflow_dispatch`) after tests pass.
- **Frontend build is Vite**, not CRA/CRACO. Same `build/` output for nginx and Capacitor; no inline runtime chunk (CSP unchanged).
- **Login/register/password-reset use the same RTK API client** as the rest of the app (`usersApi` + `authClient.js`).
- **Scoring is an explicit `score_workout` / `unscore_workout` call** (`Workout.save(score=True)` still delegates so imports and tests keep working).
- **Polling pauses while the tab is hidden**.
- **Native `window.confirm` / `window.alert` replaced** with an in-app dialog.
- **How-to copy is provider-neutral** (Strava / Garmin / Health Connect).
- **`print()` in scorer, syncs, emails, point recalc is now `logger`**.
- **Uploaded pictures are resized** (avatars ≤512px, coach photos ≤1600px) before save.
- **Joining a competition/team no longer re-saves the parent row** (m2m add already scores; the extra save re-ran competition-change plumbing).
- **Feed membership uses `exists()`** like stats, not a full user-id list, and skips a wasted Competition fetch on cache hits.
- **Token blacklist on delete/unlink is one `bulk_create`**, not one insert per outstanding token.
- **`?my=` workout/user filters actually mean "the current user"** (they compared pk to the user id, which hid real workouts).

### Security
- **APK update link is a hardcoded path on a sanitized http(s) origin** — the native server-address field no longer flows into `href` as raw DOM text (CodeQL `js/xss-through-dom`).
- **User list no longer exposes co-participants' last names** (emails, staff flags, Garmin/Health ids, equalizer factors were already stripped; first name stays for the transfer-ownership picker).
- **Activity goals and teams cannot be re-parented** onto another competition via PATCH.
- **X-Accel-Redirect paths reject `..` / absolute names** so a poisoned ImageField cannot point nginx outside MEDIA_ROOT.
- **Help accordion no longer uses `dangerouslySetInnerHTML`** (static copy is JSX).
- **Team join is on the `join` throttle** (was unthrottled join-code-adjacent).
- **Celery POST is allowlisted** — staff can only enqueue known operational tasks, not an arbitrary registered name.
- **Uploaded images are verified and re-encoded with Pillow** (pixels, not the client Content-Type).
- **Per-resource permission classes** replace duck-typed `IsOwnerOrReadOnly` on workouts, competitions, teams, and goals. Points stay read-only + authenticated.
- **Permissions-Policy allows `camera=(self)`** so photo posts (`<input capture>`) are not blocked.
- **Logout now actually wipes the session on shared devices** — the logout/login/register flows reset only 6 of the 12 RTK Query slices, and the store re-persisted itself into `localStorage.appState` ~2s after `localStorage.clear()`, so admin site settings, team rosters and other cached API data survived "logout" in the browser. All three flows now dispatch the store-wide `RESET_STORE`. Also: `/logout` added to the reauth guard's public paths (the bottom nav's still-subscribed `me` query 401'd mid-logout and redirected to `/login?redirect=/logout` - the next login navigated back to /logout and wiped the just-issued tokens, a login-logout loop); the native app's server address (`wc_server_url`) survives the wipe (its loss stranded the APK's registration and post-logout API calls); per-device user leftovers (`wc_equalizer_inputs`, coach ping baseline) are cleared on login/logout; `health_developer_password` added to both secret scrub lists (was missing from the Redux persistence scrub and the Sentry redaction).
- **Open Wearables developer login no longer internet-exposed** — the new `/health/` route proxies the whole OW API for the phone flow; the developer login endpoint (admin-equivalent for the OW instance) and the API docs/schema are now 404 through it. Phones never need them (tokens come from the single-use code redeem); our backend logs in via the internal URL.

### Fixed
- **Android Java/Kotlin quality** — Capacitor's placeholder tests still lived under `com.getcapacitor.myapp` and asserted `com.getcapacitor.app` (they would fail if CI ran them). Replaced with a real-package context test and host-allowlist unit tests. Also: `allowBackup` off (Health Connect tokens must not hit cloud backup), FileProvider limited to app cache instead of the whole external volume, Health plugin coroutines cancelled on destroy, and SDK errors logged instead of being forwarded into the WebView.
- **CodeQL alerts on the Coach photo preview, APK update link, and equalizer storage** — the preview `<img>` now draws a decoded bitmap (not a raw blob URL of the pick); the in-app update button always links the same-origin `/download/workout-challenge.apk` (the JSON-supplied URL is ignored, and `getServerUrl` was never imported so the href was `undefined/…`); the equalizer no longer writes gender to localStorage (it already lives on the profile).
- **Editing a challenge goal now rescores the whole challenge** — a target/metric change previously only enqueued a cap recalc on the old `points_raw`, so changing 150 min → 300 min left every workout at the old raw score. Raw points are recomputed for every workout in the challenge window, then caps are reapplied from day one.
- **Coach photo posts can come from the gallery, not only the camera** — `capture="user"` on the file input forced the camera on phones and hid the library. The composer now offers Camera and Gallery as separate actions (gallery is a file input with no `capture` attribute).
- **Switching the coach no longer rewrites every old post's picture** — the feed serialized `config.persona` live, so picking a new persona replaced avatars on historical bubbles. Each message now snapshots the persona that was on duty when it was written.
- **Health Connect 5 km runs showing up as ~2.x km** — when Open Wearables omitted `distance_meters` (common on Android), `Workout.save` invented a MET×duration estimate (easy-run MET 7.8 × 20 min ≈ 2.6 km). Imports no longer estimate distance; metres/km/pace are parsed from the OW payload, and a 5.0 that is already kilometres is not divided by 1000 again.
- **Health "Re-Sync" on the Android app now also nudges the phone** — the button only polled the server, so nothing new arrived until Health Connect had already been pushed. Tapping it now kicks native background sync first.
- **Protected pictures refuse indexing and shared-cache storage** — `robots.txt` now disallows `/api/`, `/media/` and `/protected-media/`; picture responses send `Cache-Control: private, no-store`, `X-Robots-Tag: noindex, nofollow, noarchive, nosnippet` and `Cross-Origin-Resource-Policy: same-origin`. `/media/` stays 404 and `/protected-media/` stays nginx-`internal`.
- **Password-reset polish: real error messages and a working footer link** — the reset flow (login → "Forgot Password?" → email link → new password) existed end-to-end but had two visible defects: the reset email passed the raw reply-to *list* to the footer template (`mailto:['support@…']` / `mailto:None` - every other email passes a single address), and the frontend only read `parsedError.detail`, so the two most common failures - an invalid/expired reset link and a rejected weak password (both DRF `non_field_errors`) - surfaced as "Bad Request (400) - Unknown error". The email now gets a single reply-to address like its siblings, and both reset API helpers extract the first human-readable message (`detail` / `non_field_errors` / field errors). Nine new tests cover the flow: identical 200s for known/unknown addresses (no user enumeration), case-insensitive email lookup, bad uid/token rejection, weak-password rejection, session blacklist + token one-time use on reset, and the email task's content.
- **Coach-page photos never got the roast remix (and never reached hot-or-not)** — the Coach page's photo button always posts the picture as a reply to the coach's latest message, and the reply pipeline (`post_reply_reaction`) had no roast path at all: it posted the text reaction and ended, so no edited picture was ever generated and the hot-or-not box (which only lists coach reactions carrying an image) stayed empty. Photo replies now earn the same roast remix as thread-root photo posts; the roast hangs under the thread root so it renders in the thread.
- **Stale avatars after re-uploading a profile/persona picture** — the authenticated image loader cached blob URLs by (stable) URL forever, so a re-upload kept showing the old picture until a full reload. Uploads now invalidate the cache entry (and blob URLs are revoked on eviction). Also: a removed picture no longer keeps rendering its stale blob.
- **"What's new" popup never appeared in the Android app** — it fetched a relative `/api/version/`, which resolves to the WebView's own `https://localhost` origin instead of the server.
- **Challenge page error box showed "undefined /"** — the stats-error branch rendered the competition query's error fields.
- **Dashboard crash when a competition's stats query fails** — the row dereferenced `stats.competition` unguarded and the error boundary took down the whole page; it now renders a dash.
- **Team creation failure was silent and threw** — `result.data.id` was used without checking the mutation result.
- **Activity-goal form robustness** — cleared optional min/max fields no longer send `""` (DRF 400); error messages accumulate correctly (functional state updates, only the last one survived before); a retry after a partial save no longer duplicates the goals that were created on the first attempt (the form re-syncs from the server state).
- **Goal boxes and "How Points Work" now show the same numbers** — the info view scales kcal/kJ/km targets and limits by your personal equalizer factors, matching the challenge page (it showed raw values before).

### Performance
- **Capped-points recalculation is batched and race-free** — the recalc task selected every Points row's workout one query at a time (N+1 via the Scorer's per-row dereferences), wrote one full-row UPDATE per row, and deleted RecalcRequests created mid-run unprocessed (stale caps until the next coincidental re-trigger). Now: `select_related`, `bulk_update` (500-row batches), an id snapshot so mid-run requests survive, and one `in_bulk` goal fetch for all groups.
- **Scorer bulk paths batch their writes** — new workout / new goal / competition date changes / user joins / scaling-factor and sport-factor re-scores all wrote per-row INSERTs and re-read the sport factors per row; they now use `bulk_create`/`bulk_update`, hoisted factor maps, and `select_related`/`prefetch_related` (a 500-workout user joining a 3-goal challenge went from ~1500 sequential INSERTs to a handful of round trips). A start_date shortening only enqueues recalcs for (user, goal) pairs that actually lost points (was the full cartesian product).
- **Hourly syncs no longer churn caches for nothing** — re-saving an unchanged activity early-returns before the stats-cache bust + recalc enqueue (previously every known activity, per user, per hour, invalidated every challenge snapshot it touched). Garmin/Health syncs load only the fetched page's ids instead of the whole table's provider rows; Strava's redundant whole-table id set is gone (the per-page map already covers it, including the cross-account takeover guard).
- **Activity feed endpoint is cached per stats generation (30s TTL)** — it rescanned the competition's entire Points table twice per request, uncached, on every 60-90s poll; it now shares the stats generation key (permission check still runs first on every request).
- **Settings resolution cached for 60s** — Strava rate-limit checks, LLM config and OW connector config each hit the SiteSettings row on every call; now cached briefly and invalidated on save, so admin edits still apply without restart.
- **Stats tail: one query less** — owner `select_related` and `len(members)` instead of a second COUNT query.
- **Weekly/leaderboard emails: one task per user** — the scheduler joins produced one row per active competition, so users in N challenges got N duplicate emails; both queries now use `distinct()`.

### Added

- **"How Points Work" info view in every challenge** — a new info button in the challenge header opens the actual scoring math for THAT challenge: each goal with its target/period as a plain formula (`points = minutes ÷ target × 100 × activity factor`), its per-activity/day/week floors and caps, whether daily step totals count, the site-wide activity-type factors, and your personal equalizer factors (effort %/distance %) with a pointer to the goal equalizer.
- **Admins can tune the points calculation per activity type** — Admin Settings → "Points Calculation" opens an editor for site-wide multipliers per sport (e.g. Swim ×1.5, Walk ×0.8; 1.00 = neutral). Stored on the Site Settings row (`points_sport_factors`, new migration `site_settings/0005`), applied by the scorer on every scored workout (60s-cached), and saving re-scores all affected existing points rows + enqueues the cap recalc automatically. Read back for everyone via `GET /api/points-factors/` (powers the info view above).

### Fixed
- **Activity-goal edits now refresh the challenge page right away** — the goal form only invalidated its own cache namespace, but the page reads stats + feed, so edited/deleted/new goals lingered until the 90s poll (and the alert text claimed "up to 10 minutes"). Saving now reuses the workout-edit pattern: stats/feed re-fetch immediately and again at ~15s/35s (bracketing the server's async cap recalc), so the boxes and the "How Points Work" info view reflect the change within a minute. The factors shown in the info view are also refetched on every open (were cached up to 12h after an admin edit).
- **Migration drift in drill_instructor resolved without touching the DB** — `0012` added the one-comment-per-workout unique constraint as a deliberately DB-only guard (its IntegrityError is what suppresses double coach comments under concurrent tasks), but as a plain `AddConstraint` it also entered the migration *state*, so `makemigrations --check` permanently wanted to drop a protection the code relies on. `0013` is a `SeparateDatabaseAndState` state-only removal: the model state is clean again and the database keeps enforcing the guard (verified: sqlmigrate is a no-op).
- **Goal equalizer forgot your inputs on every open** — the modal only ever loaded the profile gender and otherwise fell back to the hardcoded defaults (35y/180cm/75kg), because the raw inputs are intentionally never sent to the server ("stay on your device") - but they were never stored on the device either. They now persist in localStorage (`wc_equalizer_inputs`) and are pre-filled on reopen; still only the two derived percent factors ever leave the device.
- **Garmin: daily step totals were imported as workouts** — some devices/loggers push all-day step summaries into the Garmin activity list; the sync mapped them to a generic "Workout" row. Step-type records (`steps`/`daily_steps`/`all_day_steps`/`step_tracking` typeKeys - exact matches only, so real stair-stepper workouts keep importing) are now skipped, and a row imported by an earlier version is deleted again on the next sync (per-object delete, so points recalc fires). Covered by two new tests (skip + cleanup, stepper still imports).
- **Health Connect "host not found" in the Android app** — the connection code handed phones the LAN/internal Open Wearables address (`HEALTH_PUBLIC_URL`, e.g. `http://<server-ip>:8001`): unreachable on mobile data and mixed-content-blocked under the HTTPS app on Wi-Fi. The container nginx now serves the OW API under the app's own domain at `/health/` (variable `proxy_pass` + docker resolver, so nginx boots fine when the health profile is off; verified end-to-end against a live stack), and `HEALTH_PUBLIC_URL` defaults to `MAIN_HOST/health` instead of the internal hostname - no reverse-proxy rule or LAN exposure needed any more (`OW_BIND` can go back to loopback). The app also names the cause when the health server can't be reached instead of surfacing a raw fetch error.
- **Android app updates rejected ("app not installed"), forcing uninstall + reinstall** — the `apk` CI job had no signing material, so `app/build.gradle` silently fell back to the debug key: every CI runner generated a fresh ephemeral debug keystore and **every release APK carried a different signature**. Android refuses in-place updates across signing identities (and the locally-built APK is release-key-signed, mismatching CI too), so no working update path existed. The CI now signs releases with the real release key when the `ANDROID_KEYSTORE_BASE64` / `ANDROID_KEYSTORE_PASSWORD` / `ANDROID_KEY_ALIAS` / `ANDROID_KEY_PASSWORD` secrets are configured (it materializes `~/.gradle/workout-signing.properties`, which `build.gradle` already auto-discovers); forks without the secrets keep the debug fallback. Note for existing installs: an APK signed by a CI debug key must be uninstalled once - afterwards every update installs in place, data kept.
- **App "disconnects" after a while (stale data, missing profile pictures) although the session is valid** — root cause was token-refresh starvation: `POST /api/token/refresh/` shared the brute-force `auth` throttle bucket (`30/hour`, per IP) with password login, while the app legitimately needs one refresh per 5-minute access-token lifetime (~12/hour per foreground device, plus cold-start auto-login) — and mobile users share the per-IP budget via carrier-grade NAT. Once the bucket was empty, refresh answers 429 and the frontend treated *any* refresh failure as "session dead": it hard-redirected to /login and `apiRefreshToken()` even **deleted the still-valid refresh token** on 429 *or a mere network hiccup*, turning a transient throttle into a forced re-login (which then failed too - same bucket). Fix: refresh now has its own `auth_refresh` bucket (`300/hour` - a 256-bit rotating token is not password-guessable), `auth` stays at 30/hour for real credential guessing; the frontend only logs out when the refresh endpoint confirms the token is dead (400/401), and keeps tokens + retries on 429/5xx/network errors. Regression tests cover the scope split, throttling independence and rotation reuse-rejection.
- **Android: "Save & reload" on the server-address field did nothing** — the ServerField `<form>` was nested inside the login `<form>`. Submit events never cross a form boundary while bubbling (the outer form's submission behavior stops propagation), so React's root-delegated `onSubmit` on the inner form never fired: the address was never stored, the page never reloaded, and every login attempt then went to a server that was never set (reproduced in headless Chromium: save handler 0 calls, localStorage empty). Never noticed before because the per-deployment APK (baked `MAIN_HOST`) never requires saving. ServerField now renders as a sibling of the login form - click *and* Enter both save reliably.
- **`apk` CI job: Capacitor CLI requires Node >= 22** — the job pinned Node 20, so `npx cap sync android` died with "The Capacitor CLI requires NodeJS >=22.0.0" after the web build had already succeeded; no release APK has been attached by CI since the Capacitor 8 upgrade. The job now sets up Node 22.
- **Android: profile pictures STILL missing + forced login on every app reopen** — two follow-ups to the avatar/session work: (1) the native avatar loader passed `CapacitorHttp`'s blob response straight to `FileReader.readAsDataURL()`, but the Android bridge returns binary bodies as a **base64 string** (`HttpRequestHandler.readStreamAsBase64`), not a `Blob` - the call threw a TypeError, the catch swallowed it and every avatar silently fell back to the placeholder; the loader now builds the `data:` URL directly from the base64 payload + response Content-Type (whitespace-stripped - Android's `Base64.DEFAULT` wraps lines). (2) `apiRefreshToken()` (the login page's auto-login) stored only the new *access* token and dropped the *rotated refresh token* - with `ROTATE_REFRESH_TOKENS` + `BLACKLIST_AFTER_ROTATION` the just-used refresh token is dead the moment the response arrives, so localStorage kept a blacklisted token and the next refresh (minutes later) failed: every app reopen ended back at the credentials form. The rotated refresh token is now stored, and the Welcome page (the APK's cold-start URL) redirects straight to the dashboard when a refresh token exists - an expired one still bounces to /login via the normal reauth path.
- **In-app update banner never appeared in the Android app** — the check fetches `/download/apk-version.json` from the WebView (origin `https://localhost`), but nginx's `/download/` location sent no `Access-Control-Allow-Origin`, so the WebView hid the response and the check died silently in its catch. The location now answers with `Access-Control-Allow-Origin: *` (public, unauthenticated files).
- **Android: "OWHealth plugin is not implemented" + missing avatars** — the custom OWHealth plugin was registered *after* `super.onCreate()`, but `BridgeActivity.onCreate` builds the Bridge and consumes the plugin list in that call, so the plugin never existed; it is now registered before (Capacitor's documented order). Profile/persona pictures failed silently in the WebView: the authenticated loader now uses `CapacitorHttp` (native OkHttp - no WebView CORS/blob quirks) and renders via `data:` URLs (`safeImageSrc` allows `data:image/`).
- **Health Connect linking in the Android app died with "Failed to fetch"** — the app redeems the invitation code from its Capacitor WebView (origin `https://localhost`), but the bundled Open Wearables defaults `CORS_ORIGINS` to *empty*, so its CORSMiddleware never emitted `Access-Control-Allow-Origin` and the WebView blocked every response (preflight and POST both). The `openwearables` service now sets a default CORS allowance for the app origin (`OW_CORS_ORIGINS` knob) — **as a JSON list** (`["https://localhost"]`), because pydantic-settings JSON-decodes list-typed env vars and a bare string makes OW crash at startup (verified against the pinned image).
- **The `apk` CI job never shipped an APK** — every release so far carries only `docker-compose.yml` + `.env.example`: GitHub Actions sets `CI=true`, which makes the CRA build inside the apk job treat the (tolerated) ESLint warnings as fatal errors, so "Build web bundle" died before Gradle ever ran. The step now builds with `CI=false`, matching local builds - reproduced and verified. The upload step had a second latent bug: `gh release upload file.apk#workout-challenge.apk` sets the asset *label*, not its name, so the release would have shipped `app-release.apk`, which `update_apk_from_release.sh` never finds - the step now renames the file before upload. Release `0.11.0` was back-filled manually (locally built APK, correctly stamped 0.11.0/101).
- **`update_apk_from_release.sh` no longer needs the gh CLI** — it now uses plain curl + python3 (no interactive `gh auth login` on the server, so it is actually cron-friendly on a fresh VPS), auto-detects the GitHub repo from the running image's `org.opencontainers.image.source` label (git remote / `REPO_SLUG` as fallback), works on public repos without any token (`GITHUB_TOKEN` only for private forks), and fails with a clear "release X has no APK attached - did the apk CI job succeed?" message instead of gh's opaque pattern error.

### Security
- **Dependabot alert 110 (`postcss`, CVE-2026-69153) resolved** — the flagged instance is `postcss@7.0.39`, nested under `resolve-url-loader` in the react-scripts 5 build chain; no resolve-url-loader release supports postcss 8, so it is structurally not upgradable (forcing it would break the CSS build). The vulnerable code path - processing attacker-controlled CSS with a malicious `sourceMappingURL` - is never exercised: the loader only rewrites our own checked-in CSS at image build time. The first-party postcss (root devDependency) floor is now pinned at `^8.5.23` (lock already resolved 8.5.25, i.e. patched) so it can never regress into the vulnerable range, and the alert is dismissed on GitHub as tolerable risk with this justification.
- **CodeQL `js/xss-through-dom` on the persona avatar** — the pre-upload preview in the persona editor passes a DOM-derived object URL through the persona payload into `<img src>`. Practically unexploitable (browser-minted `blob:` URLs can't execute script in an image), but the sinks are now whitelist-guarded: only `blob:` and same-origin relative URLs may reach `<img src>` (`safeImageSrc()` in `PersonaAvatar.js`), and - the genuinely valuable part - the JWT-carrying image fetch in `protectedMedia.js` now only requests same-origin relative paths, so a malicious API payload can never point the authenticated fetch at an attacker host to exfiltrate the token.
- **All uploaded pictures are no longer public** — uploaded images (Drill Instructor persona pictures *and* user profile pictures) must never be reachable without a login (search engines, hotlinks, scraped `/media/` trees; persona artwork may additionally be copyrighted material). Each file is now served only through an authenticated endpoint - `GET /api/drill-instructor/persona/<id>/picture/` (any logged-in user) and `GET /api/user/<id>/picture/` (the owner or a co-participant; `/api/user/me/picture/` works too): Django checks the JWT and hands delivery to nginx via `X-Accel-Redirect` from a non-public `internal` location (`/protected-media/`). The whole `/media/` tree now answers 404 from the outside. Responses carry `X-Robots-Tag: noindex, nofollow` and `Cache-Control: private, no-cache` (the URLs are stable per user/persona, so browsers revalidate via ETag and see an uploaded replacement immediately, while shared caches never store the bytes). The API payloads (user, persona, drill-message, leaderboard stats) expose only these endpoint URLs (uploads moved to write-only `profile_picture_upload` fields), and the frontend renders the images from object URLs fetched with the JWT (`blob:` added to the CSP `img-src`). Browser push icons intentionally fall back to the built-in artwork for pictured personas - notification icons are fetched by the browser without credentials.

- **Remaining Dependabot highs eliminated via `overrides`** — `underscore ^1.13.8` (jsonpath/bfj chain, semver-safe), `serialize-javascript ^7.0.7` (forces both the terser-webpack-plugin and the abandoned workbox `rollup-plugin-terser` copies past the patch), and `@svgr/webpack ^6.5.1` (drags svgo 1.3.2 → 2.8.3+ and nth-check 1.0.2 → 2.1.1; safe here because the project never imports SVGs as React components, so the loader code path never executes). Production build verified with all overrides. What stays open is not upgradable or not applicable: `postcss@7` via `resolve-url-loader` (API-incompatible with postcss 8; runs only on our own checked-in CSS at build time), the `webpack-dev-server`/`sockjs`/`uuid`/`@tootallnate/once` dev chain (`npm start` only, never in the shipped bundle, no v4 backports exist), and the react-router RSC advisory (no SSR/RSC in this SPA). The structural cure for this whole alert class remains the react-scripts → Vite migration.
- **CodeQL code-scanning findings (9)** — (1) tainted-format-string in the competition page's error `console.log` (URL param was concatenated into the format position; now passed as a separate argument); (2) eight `py/stack-trace-exposure` spots where raw exception text went into HTTP responses - the celery task admin views, the Garmin link/sync views (upstream errors can echo account details), and the push test-ping endpoint, which now returns status-mapped hints + exception type instead of provider error bodies. All affected views log the full exception server-side.
- **npm dependency audit (107 Dependabot alerts)** — `react-router-dom` bumped `^7.5.1 → ^7.18.2` (clears all 15 react-router advisories incl. open redirects and the vendored `turbo-stream` RCE) and `lodash` `^4.17.21 → ^4.18.1` (template code-injection + prototype pollution) - both shipped in the browser bundle; a semver-safe `npm audit fix` pass on top cleared every **critical** alert (form-data, shell-quote, websocket-driver) and most highs. What remains is build-time-only (react-scripts/webpack chain - svgo, postcss, nth-check, workbox, …) which never ships to users' browsers, plus one react-router RSC-mode CSRF advisory (GHSA-qwww-vcr4-c8h2) that only affects framework-mode server actions - this app is a client-side SPA without SSR/RSC, so the vulnerable code path does not exist. A full structural fix means migrating off `react-scripts` (e.g. Vite) - tracked separately.
- **Arbitrary points minting closed** — `POST /api/point/` was a full `ModelViewSet` whose permission class lets any authenticated user through while `create()` never runs object-level checks, so anyone could forge `points_raw`/`points_capped` for any goal and any (even someone else's) workout. The endpoint is now read-only; points are computed exclusively by the scorer.
- **Stats cache no longer bypasses authorization** — `CompetitionStatsQueryView` is wrapped in `cache_page(30)`, and the competition-membership check only ran inside the view body, so on a cache hit any authenticated user could read the stats of a competition they don't participate in. The check now lives in `has_permission`, which DRF runs before the cache lookup.
- **Cross-account workout takeover via Strava sync closed** — `sync_strava` updated any existing workout matching a `strava_id` (unique across the whole table) and reassigned it to the syncing user. It now only touches workouts the syncing user actually owns.
- **Strava refresh tokens encrypted at rest** — they were stored plaintext while Garmin tokens were already Fernet-encrypted. Both now go through the shared `custom_user/token_crypto.py` (key from `GARMIN_TOKEN_KEY` or `SECRET_KEY`); existing plaintext rows keep working and are re-saved encrypted on their first successful use. Migration `custom_user/0006` widens the column for the ciphertext.
- **Container hardening** — gunicorn, celery worker/beat and Flower now run as an unprivileged `app` user and Redis as the `redis` user (previously everything ran as root); the container drops all capabilities and adds back only what it needs (`NET_BIND_SERVICE`, `SETUID`/`SETGID`, `CHOWN`, `DAC_OVERRIDE`) plus `no-new-privileges`. Gunicorn binds loopback (nginx proxies internally) and is no longer published to the host; the unauthenticated supervisord web UI binds loopback inside the container and its host port mapping is removed (use `docker compose exec workoutchallenge supervisorctl -c /etc/supervisord.conf status`); Redis binds localhost only.
- **Flower requires basic auth** — the task-monitoring UI exposed task payloads and controls without any login. It now defaults to `admin` / your `SECRET_KEY` (override with `FLOWER_USER` / `FLOWER_PASSWORD`).
- **`SECRET_KEY` required, `DEBUG` off by default** — docker-compose refused neither the publicly-known dev key nor `DEBUG=true` before; both are now hard/opt-in like `POSTGRES_PASSWORD`.
- **Stricter Content-Security-Policy** — `script-src` no longer allows `'unsafe-inline'`: the frontend builds with `INLINE_RUNTIME_CHUNK=false` and the pre-paint theme bootstrap moved to the external `/theme-init.js`. Also: `server_tokens off`, and the `/api/` error log dropped from `debug` (it recorded join-token URLs) to `warn`.
- **JWTs no longer written to the browser console** — three auth-flow log lines printed the full access token, which Sentry breadcrumbs would have shipped off-site on any error.
- **Authenticated API cache purged on logout** — the service worker keeps `/api/*` responses as an offline fallback; they are now deleted on logout so a shared device can't read the previous user's data.
- **GitHub Actions pinned to commit SHAs** — all workflow actions (checkout, docker setup-qemu/buildx/login/build-push, github-tag-action) were mutable tags that a supply-chain repoint could use to exfiltrate DockerHub credentials or push to the repo; they are now SHA-pinned, `actions/checkout` upgraded v2/v3 → v4, and every job declares a minimal `permissions:` block.
- **Smaller fixes** — user-controlled path segments are URL-encoded in the join/Strava-link API calls, all `target="_blank"` links carry `rel="noopener noreferrer"`, password-reset lookup is case-insensitive (mixed-case registrations previously never got the email), Strava API calls have hard timeouts, sync logs no longer print user email addresses, and the dev DB-clean script no longer deletes files inside the machine's installed Django packages.

### Changed
- **"Link a Service" instead of "Link Strava for Automatic Import"** — the unlinked call-to-action in My Workouts is now provider-neutral and opens the personal settings directly (all three import providers - Strava, Garmin, Apple/Google Health - link there), matching the multi-provider world.
- **Lean-up pass (screened, surgical, test-gated)** — dead code removed (Strava QR helpers, dead push helpers, `PointsViewSet` left for external API, dead React files/exports/slices/providers: dynamicForms/Modals, counter/modal/auth/points slices, @tanstack/react-query, react-content-loader, @sentry/tracing, ~90 unused imports/vars), and verified performance wins: Strava/Garmin/Health syncs now bulk-fetch existing workouts (`in_bulk`, one query per page instead of per activity) and skip NULL provider rows; drill feed replies use an ordered `Prefetch` (was one query per thread root, 60 s-polled); `_user_rank` drops its redundant aggregate; competition/team lists prefetch `user` with Python-side sort (was N+1 per row); VAPID key parse memoized; duplicate `CommonMiddleware` removed; store persistence throttled to 2 s (was a full JSON.stringify per dispatched action); chart data/options memoized; index keys on real ids; logout side effects moved into `useEffect`. All 124 backend tests + production build green, zero `no-unused-vars` warnings left.
- **Pre-built Docker image pulled by default** — `docker-compose.yml` now names the CI-published `ghcr.io/bandulix/workout_challenge:latest` image with `pull_policy: missing`, so a plain `docker compose up -d` downloads the multi-arch build (amd64 + arm64) instead of compiling locally (~15 min → ~1 min first start). `docker compose build` / `--build` still builds from source for development.
- **Home welcome block is compact now** — smaller profile picture with the name beside it and smaller type, matching the lean competition header style.
- **Competition header: title gets its own row** — the name was truncated between the workout count and the action buttons in smartphone view; it now spans the full width with counts + icon actions on a second row.
- **Refresh Competition button removed** — the page refreshes itself: when the Drill Instructor posts a new comment (fired right after a workout is logged and scored), feed/stats/competition refetch automatically (60s poll, cache shared with the Coach's Corner). The existing 90s polling stays as fallback for competitions without a coach.
- **Home screen reordered** — the 30 Day Activity block (with personal goals and streak) now sits directly under the welcome block, above My Workouts; the workout list shows only the 5 most recent trainings, explicitly sorted newest-first (header notes "latest 5").
- **Strava & Garmin now sync every hour** — the beat schedule was once per day (04:44 / 04:54) and both sync tasks additionally skipped any user synced within the last 6 hours, so a workout could take over a day to show up. The `strava_sync` / `garmin_sync` PeriodicTasks now run hourly (:44 / :54, kept 10 minutes apart so they never compete for the worker) and the per-user throttle is lowered to 55 minutes, so activities land in the app at most ~1 hour after recording. Strava API usage stays far below the rate limits (one list request per user per run; detail requests only for new activities).
- **Login now lasts a month of inactivity** — the JWT refresh token lifetime was raised from 5 to 31 days (`JWT_REFRESH_DAYS` env var). With token rotation the validity re-extends on every app use, so active users never see the login screen again; a login is only required after ~1 month without opening the app. Existing sessions pick up the new lifetime automatically at their next refresh.
- **Drill Instructor personas are admin-managed now** — previously any authenticated user could create personas and edit their own, which meant a regular user could rewrite the system prompt of a persona on duty in someone else's competition (prompt-injection-as-a-service). Persona create/update/delete is now staff-only end to end: the API returns 403 for non-staff writes, and the Coach page only shows the "Manage" button (and its persona editor) to admins. The library stays readable for everyone, so challenge owners can still pick any persona for their competition. The persona's "Voice & style briefing" (the system prompt) is also admin-only now - it is neither serialized for regular users nor rendered in the Coach page's persona detail dialog.
- **Coach page reworked** — the "Coach wire" message list is gone (the hero's speech bubble still shows the latest coach message). In its place, a "My challenges" block sits directly under the "On duty" hero: every challenge with its date range and a Running/Upcoming/Finished chip, one tap straight into the competition page. The page is now a single column (hero → My challenges → push opt-in → the roaster).

### Removed
- **Django admin link in Admin Settings** — it pointed at `/admin/...`, which the container nginx deliberately does not expose (only `/api/` is proxied; everything else serves the SPA), so the link always landed on a broken page. Site settings are managed in the app's Admin Settings UI.
- **Postgres host port mapping** — the `database` service no longer publishes `5432` to the host; it was optional and only used for host-side `psql`. The `POSTGRES_BIND` / `POSTGRES_HOST_PORT` env vars are gone with it. If a running deployment previously relied on the mapping, connect via `docker compose exec database psql -U postgres workoutchallenge` instead (and delete the two vars from your `.env` if you added them).

### Added
- **Releases now ship the APK automatically** — a new `apk` job in `prod-deploy.yml` builds a generic Android APK on every release (Node 20 + JDK 21 + Android SDK 36, version-stamped from the tag and commit count) and attaches it plus `apk-version.json` to the GitHub Release. `scripts/update_apk_from_release.sh` fetches it onto a deployment (optionally from cron, optionally for a specific tag), so the app and the in-app update banner always match the deployed version - the "whatever we deploy, the APK follows" guarantee.
- **Native coach pings in the Android app** — Web Push (VAPID) does not work inside an Android WebView, so the app now raises real Android notifications itself: it polls the coach feed while logged in and notifies on new coach-authored messages (workout comments, random group pushes, quiet-day nudges, and the coach's reactions to your replies - thread nesting included). Baseline on first run (no history spam), permission asked once (Android 13+), silent when logged out or denied - no Firebase, no server changes (`@capacitor/local-notifications` + `utils/nativeCoachPings.js`).
- **Activity-source switching works in the Android app too** — the Settings selector (Strava / Garmin / Google Health Connect) now drives the phone-side sync as well: switching to Health starts the native background sync, switching away pauses it (new `stopSync` bridge method + `nativeHealthSetSource`), so the phone never burns battery pushing workouts the server would skip anyway. Switches made on *other* devices reconcile on the next app start (bottomNav watches `activity_source_effective`).
- **In-app update check for the sideloaded APK** — `build_apk.sh` stamps every build with `versionName` (git tag) and a monotonic `versionCode` (commit count) and publishes `apk-version.json` next to the APK on the stack. The app compares its own build (`@capacitor/app` `getInfo`) against it and shows a dismissible "App update available" banner on the dashboard that links the download; Android installs it over the top (same signing key = update, all data kept). Dismissal is remembered per versionCode, so it re-appears only for the next newer build.
- **Native Android app (sideload APK) with built-in Health Connect sync** — the PWA now also ships as a Capacitor Android app (`src-frontend/android/`) with the Open Wearables Android SDK bridged into the web app via a custom Kotlin plugin (`OWHealthPlugin`: configure/sign-in/permissions/background-sync/status/sign-out, pinned to SDK `v0.9.0` via JitPack). Inside the app, *Settings → Apple / Google Health* turns into a one-tap flow: the app redeems the connection code itself against OW's public endpoint, shows the Health Connect permission dialog and starts the WorkManager background sync - no second app, no code typing (`utils/nativeHealth.js`, gated behind `Capacitor.isNativePlatform()`; browsers keep the manual code flow). Release builds sign from `~/.gradle/workout-signing.properties` (outside the repo, debug-key fallback) so a Play Store AAB stays possible later. One APK works on every instance: the login screen gains a one-time server-address entry in the native app (an APK cannot know where it was downloaded from), resolved centrally via `utils/serverUrl.js` across RTK queries, login fetches and avatar images; `scripts/build_apk.sh` bakes the deployment's `.env` `MAIN_HOST` as the pre-filled default (or builds fully generic without it, warning when `HOSTS` lacks the app's `https://localhost` CORS origin) and **publishes the APK onto the stack** - nginx serves it at `/download/workout-challenge.apk` (attachment, no-cache), and the Settings health section offers that download button to Android browsers (HEAD-probed, shown only when published) next to the code flow; inside the native app the section reads "Google Health Connect" with the one-tap flow.
- **Open Wearables bundled into the main `docker-compose.yml` (opt-in `health` profile)** — no second stack to deploy: `docker compose --profile health up -d` builds and runs the whole Open Wearables instance (API + worker + beat + own Postgres + own Redis, image built from the pinned upstream commit `27ccd87`, since no official image is published). `HEALTH_BASE_URL` defaults to the internal `http://openwearables:8000`; the connector authenticates with the seeded OW admin developer (defaults `admin@example.com` / your `SECRET_KEY`, overridable via `OW_ADMIN_*` / `HEALTH_DEVELOPER_*` / Site Settings), so **no API-key minting step is needed at all**. A new `HEALTH_PUBLIC_URL` (Site Settings too) separates the phone-facing address shown in connection codes from the server-internal one. The API publishes on `127.0.0.1:8001` by default (`OW_BIND`/`OW_PORT` knobs) for reverse-proxy fronting.
- **Apple Health / Google Health Connect import via Open Wearables (new connector, Strava fully optional)** — a third activity source that reaches the two on-device health stores no cloud API exists for. The server polls a self-hosted [Open Wearables](https://github.com/the-momentum/open-wearables) instance (MIT, deploys beside this stack) whose phone app pushes Apple HealthKit / Health Connect workouts up from the device. Connector follows the established Strava/Garmin shape: instance URL + developer login in Site Settings/env (DB-over-env, password write-only + masked; a developer JWT works on every OW endpoint, so one credential pair covers polling and onboarding - login is cached and retried on 401); linking creates the OW user once (UUID stored on the user; an existing OW account with the same email is adopted on 409) and returns a single-use invitation code the athlete enters in the health app; hourly Celery beat poll (minute 34, 10 min before Strava) with 55-min per-user throttle plus a manual re-sync button on Home; dedup by the OW workout UUID (`Workout.health_id`) plus the cross-provider duplicate guard; ~80 HealthKit/Health Connect type names mapped (camelCase and UPPER_SNAKE normalized, unknown types fall back to `Workout`); intensity estimated from avg HR / kcal like Garmin. The one-source-per-user selector now handles three providers (first linked wins, explicit choice in Settings, Strava stays the legacy fallback), the settings UI offers the Health section only when the server has the connector configured (new `health_configured` flag on the user payload, one query per request), and unlinking clears a stale source selection. 17 new tests cover mapping, source resolution, sync dedup and the link/unlink/sync views.
- **Strava subscription note in the personal settings** — under the Strava link button: since Strava's June 2026 developer-program change, an active paid Strava subscription can be required for an athlete to connect third-party apps (API Policy §3.3, Standard Tier), so a failed linking attempt on Strava's side most likely means the athlete's own subscription is missing - not an app problem.
- **"Respond" button on the Coach page** — the On-duty hero's speech bubble now offers a respond link that jumps straight into the matching thread: it deep-links to `/competition/<id>?reply=<messageId>`, where Coach's Corner scrolls into view and that thread opens expanded, ready for a reply.
- **"What's new" release popup** — after every release, each user gets one popup with the changelog and a reload button. The CI-built image now carries the git tag as `APP_VERSION` (build-arg wired through `prod-deploy.yml` → Dockerfile; "dev" disables the popup for local builds) plus a copy of `CHANGELOG.md`. A new public endpoint `GET /api/version/` returns the version and the newest changelog section parsed for small screens (`workout_challenge/release_notes.py`: first `## [...]` section - `[Unreleased]` shows as "Latest changes" until version headings are adopted, markdown markers stripped, 4 sections / 12 items / 240 chars per item caps, mtime-cached). The frontend polls it on start and every 15 min (catches tabs left open across a deploy) and compares it to a `localStorage` seen-marker: first visit only records the version (no bombardment), every later release shows the popup exactly once - dismissed via "Later", the X, the backdrop, or the "Reload" button, which also guarantees the device runs the fresh build.
- **Coach threads: participants can talk back to the Drill Instructor** — every coach message in the competition's Coach's Corner is now a conversation. Any participant (owner included) can post a reply under it (new `POST /api/drill-instructor/message/<id>/reply/`, participant-only, 500 chars max, 10 replies/hour/user as an LLM-cost cap), and the coach answers each reply in its persona's voice a few seconds later (new `post_reply_reaction` Celery task with a `build_reply_prompt` that sees the original message plus the thread so far; static fallback on LLM outage). Replies and reactions are one-level threads on `DrillInstructorMessage` (new `parent` self-FK + `user` FK + `reply`/`reaction` kinds, migration `drill_instructor/0011`); the feed endpoint lists thread roots with replies nested oldest-first. The UI expands inline under each message: participant bubbles with profile picture + first name, coach bubbles with the persona's avatar/accent, and a compact reply box ("Reply to <persona>…", Enter to send) that appears only while the coach is on duty - benched coaches keep their threads readable. The replier gets a push ping with the coach's reaction when the competition's push toggle is on (to them only, not the whole group), and the persona's recent-message memory excludes participant replies so it stays in its own voice.
- **One activity source per user (no more doubled workouts)** — the same physical activity usually exists in both ecosystems (recorded on a Garmin watch, auto-synced to Strava), and until now a user with both providers linked got every workout twice: each sync only de-duplicated by its *own* provider id. Every user now resolves to exactly one import source (new `CustomUser.activity_source`, migration `custom_user/0007`): with only one provider linked it is that provider; with both linked it is an explicit choice shown as an **"Activity import source" selector** in the personal settings (falls back to Strava for legacy rows). The first linked provider becomes the source automatically, and the initial ~6-week import at link time only runs when the newly linked provider is the active source - otherwise the link response says so. The beat tasks, the per-user sync tasks and the manual re-sync buttons all refuse to run for the non-selected source (with a 400 pointing at the settings), and the dashboard hides the inactive source's re-sync button. As a second layer of defence, both syncs now skip creating a workout when the same user already has one with matching start time (±10 min) and duration (±5 min) from the other provider or a manual entry - so switching the source or re-linking never doubles history either (the Strava skip happens before the details request, saving API quota). The profile's "Update" button no longer sends the source field, so it can't revert a selector change with a stale snapshot.
- **Drill Instructor remembers its past two messages** — workout comments, quiet-day nudges and random pep talks are now generated with the persona's two most recent messages (per competition, newest first; test previews and failed generations excluded) as prompt context. The coach can refer back for continuity (callbacks, running jokes, "as I said this morning…") and - just as importantly - knows what NOT to repeat, which makes it feel noticeably more natural. Bodies are clamped to 220 chars each so history can't blow up the prompt, and the user-prompt clamp was raised accordingly.
- **Drill Instructor: random daily group push** — the instructor now posts 1-2 persona-voiced pep talks per day at random times (waking hours 07:00-22:00), independent of whether anyone trained. Each competition draws its own random slot(s) once per day (stored on the config, so beat re-runs never re-roll), the beat sweep fires every 30 minutes, and messages land in the coach feed with a "pep talk" badge plus optional browser push to all participants. Toggleable per competition ("Push the group at random times", on by default); message kind `push` joins `activity`/`test`/`nudge` in the audit log.
- **"Send test ping" button** — the coach-pings card now has a diagnostic button that fires a real push to your subscriptions and reports the per-device outcome (delivered / HTTP status / provider error), so a broken push chain can be pinpointed: nothing registered server-side, VAPID/signing failure, dead endpoint, or device-side block (permission, battery optimization, Brave's "Use Google services for push messaging" setting).
- **Invite-link registration** — when `REGISTRATION_TOKEN` is set, a valid competition join code (from a shared invite link `?join=<code>`) now doubles as the registration invite: recipients can sign up without typing the global invite token and land straight in the join dialog. The 400 error intentionally does not reveal whether the token or the join code was wrong, and the 20/hour/IP registration throttle still applies. Registration form marks the token optional when an invite link is detected; the share modal notes that no token is needed.
- **Custom profile pictures for Drill Instructor personas** — the admin can upload an image (PNG/JPEG/WebP/GIF, max 5 MB) when creating or editing a persona; it takes precedence over the built-in artwork/emoji everywhere the persona shows up: the Coach page hero and roaster, and the centre menu-bar button. New `DrillInstructorPersona.profile_picture` ImageField with migration `drill_instructor/0010`; the file is validated server-side (size + image content type) and is only served to logged-in users (see the Security entry - uploaded pictures are not public).
- **"Reset Strava connection"** — a repair button in the personal settings (right under the Strava link button, shown while linked) for a broken Strava connection: it wipes the whole linkage state - stored refresh token, athlete id, last-sync timestamp *and* the cached access token (the plain "unlink" leaves the last two behind) - without logging the user out, so Strava can be linked again from scratch via `POST /api/strava/reset/`. Workouts already imported are kept.

### Fixed
- **Coach sometimes posted the same message twice** — the workout-comment task had no idempotency guard, so any double enqueue (double submit, a sync re-import edge case, broker redelivery) produced two identical coach messages. Now DB-enforced: a conditional unique constraint (`config` × `workout` for activity comments) plus a pre-check and silent `IntegrityError` skip on losing the race - one comment per competition per workout, guaranteed at the database level. The two daily sweeps (random group pushes, quiet-day nudges) additionally got the overlap guard so a slow LLM run can't collide with its own next beat tick, and the shared `is_task_already_executing` helper no longer crashes when no worker answers (tests, broker still starting).
- **Settings modal crashed after linking a provider** — the `*_last_synced_at_fmt` values produced by the usersSlice transform are *objects* (`{epoch, date_readable, time_24h, …}`), but the Health and Garmin sections rendered them directly as React children, so the modal died with React error #31 ("Objects are not valid as a React child") as soon as a linked provider had a sync timestamp - e.g. right after a successful "Connect Health App" click. Both sections now render the object's `date_readable`/`time_24h` properties (the Garmin one was a latent pre-existing crash for synced Garmin users). Verified headlessly (Playwright): section renders, invitation code shows, zero page errors.
- **Competition page scrolled sideways on smartphones** — coach messages and thread replies (LLM pep talks with hashtag chains, pasted URLs) contained long unbreakable strings that couldn't wrap, so the thread column pushed past the viewport and the whole page could be scrolled left/right a bit. All coach/reply bodies now wrap with `break-words` (competition Coach's Corner, thread replies, and the Coach page hero bubble for the same content class).
- **First name crushed in the Home welcome block on smartphones** — the one-row header squeezed the name between the fixed 64px avatar and the always-visible workout counter (~10 characters survived on a 360px screen). The header can now wrap onto a second row on narrow widths (the counter drops below, right-aligned), so the name gets the full row first; on wider screens nothing changes.
- **Login (and every user query) 500s after pulling a newer image** — the migration modules for `competition` / `custom_user` / `workouts` lived at `src-backend/data/db_migrations/`, i.e. *inside* the `django_data` runtime volume. A named Docker volume is seeded from the image only on first creation and shadows that path forever after, so `manage.py migrate` at container start could only ever see the migrations of the *first* image ever deployed - never the ones baked into an update. Code from a newer image then queried columns the schema never got (e.g. `custom_user.activity_source` from migration `0007`), and Postgres answered `ProgrammingError` → HTTP 500 on `/api/token/` and every authenticated request. The migration modules moved to `src-backend/db_migrations/`, outside the volume (`MIGRATION_MODULES`, `manage.py`, `.gitignore`, `.dockerignore`, Dockerfile comment, dev-clean script updated). **Upgrade note:** existing deployments keep working - the DB records applied migrations by app+name, not by module path, so the next container start simply applies the migrations it had been denied (no manual volume surgery needed). The stale `data/db_migrations/` copy inside old volumes is dead weight and can be ignored.
- **White screen of death from new Strava sport types** — Strava added Basketball, Cricket, Dance, Padel, Physical Therapy and Volleyball as sport types (API changelog 2026-04-30), and the Strava sync stored `sport_type` verbatim (`choices` on the model are not DB-enforced). Six label lookups in the dashboards (`workoutTypes[sport_type].label_short` on the Home and competition pages, incl. other participants' feed entries) then threw a `TypeError`, and with no error boundary the whole React tree unmounted: users whose recent workouts used one of the new sports saw the app fail to start intermittently (only while such a workout was in the latest-5/top-4 windows) and couldn't reach the settings. Three layers of defence: (1) all label lookups now go through `sportLabelShort()`, which falls back to the raw type name instead of throwing; (2) the Strava sync maps unknown sport types to `Workout` before they reach the database; (3) a top-level error boundary now catches any render error and shows a recovery screen with a **reload button** instead of a dead white page.
- **Tapping "Settings" silently did nothing when the profile wasn't loaded** — the Me sheet only rendered the settings modal when the `user` query had data, so on a slow or failed `GET /api/user/me/` the sheet closed and no modal appeared. The tap now always opens the modal, showing a spinner while loading or an error with a retry button.
- **Challenge page lagging behind after logging a workout** — three layers kept the leaderboard stale while Home and the Coach page were already up to date: (1) the stats endpoint's blanket `cache_page(30)` could serve a pre-workout snapshot for up to 30 s - it is now a generation-keyed cache that `scorer` and the recalc task bust on every workout/point change (the 30 s TTL remains as burst absorption between changes); (2) the capped-points recalculation is async (~10 s later, throttled to 30 s), and nothing re-fetched once it had run - the workout form now re-invalidates feed/stats 15 s and 35 s after a save/delete in addition to the existing immediate invalidation; (3) the drill-message-triggered refresh and the 90 s polls stay as backstops for teammates' and Strava-synced activities.
- **Menu-bar coach picture not updating after a coach change** — `PersonaAvatar` initialised its image `src` once via `useState`, so when the Drill Instructor config (and with it the persona) changed, the centre button in the menu bar kept showing the previous coach's face until a full page reload. The `src` is now derived from the props on every render; only the load-error fallback is kept as state (keyed by the requested src, so it resets itself when the persona changes).
- **Coach page wording** — the persona block was titled "The roster"; it is now "The roaster". The note underneath is also much clearer that only challenge owners can pick a coach from the roaster (via the AI Drill Instructor settings on their competition page) instead of implying everyone could select one.
- **"Turn off coach pings" didn't turn off** — the button only deleted the server-side subscription when the *browser* still held its local push subscription; on Android the browser endpoint silently vanishes (FCM rotation, service-worker reset, site-data cleanup) while stale rows linger on the server, so the status stayed "on" and pushes kept routing to dead endpoints. Unsubscribing now always clears the server rows (`POST /api/push/unsubscribe/` without an endpoint removes all of the user's subscriptions).
- **Push notifications never sent at all** — the auto-generated VAPID private key is persisted as PEM text, but pywebpush hands any non-file string to `Vapid.from_string()`, which only parses base64url DER: every send died with "Could not deserialize key data" and was logged as a transient failure nobody saw. `vapid.py` now normalises the key into a proper `Vapid` instance (`from_pem` for PEM, `from_string` for base64url) before signing. Surfaced by the new test-ping button.
- **Push notifications dropped on Android** — the web-push TTL was 60 seconds, so FCM discarded coach pings before a dozing/battery-saving phone ever woke to receive them. TTL is now 1 hour.
- **4xx patterns that trip fail2ban/CrowdSec** — two app behaviours produced exactly the request shapes HTTP brute-force/probing scenarios ban for: (1) the quick-log workout form fetched `GET /api/workout/undefined/` (a 404) on every open because the by-id query wasn't skipped when the form opens without an id; (2) an expired session made every polling slice (feed/stats/drill/competitions/user) fire its own `POST /api/token/refresh/` at the same time - a burst of ~10 auth 401s within seconds. Token refreshes now share a single in-flight request, and the workout form skips the fetch unless it has a numeric id.
- **502 on every API call after the hardening release** — the container hung at boot and nginx answered all `/api/*` requests with `502 Bad Gateway` (login showed "Bad Gateway (502) - Unknown error"). Two faces of the same `localhost` trap: in the Alpine image `/etc/hosts` maps `localhost` to both `127.0.0.1` and `::1`, and busybox `nc` probes the IPv6 address first. Redis and gunicorn bind the IPv4 loopback only, so the supervisord readiness probes (`nc -z localhost …`) were refused on `::1` and gunicorn/celery/flower waited for Redis forever; likewise nginx round-robined the two resolved addresses for `proxy_pass http://localhost:8000` and logged a refused `::1` upstream on every other attempt. All probes and the proxy upstream now use `127.0.0.1` explicitly. Also silenced the cosmetic `[ERROR] Control server error: Permission denied: '/root/.gunicorn'` on boot (gunicorn 26 creates its management socket under `$HOME`, which supervisord leaves as root-owned `/root` for the `app` user) by passing `--no-control-socket` — supervisord owns the process lifecycle, the socket was unused.
- **Leaderboard profile pictures broken** — `competition/stats.py` built the image URL as `f"/{settings.MEDIA_URL}…"`, but Django's `LazySettings` already prepends the script prefix to `MEDIA_URL` (runtime value is `/media/`), so the API returned `//media/profile_pics/…`. A leading `//` is a protocol-relative URL - the browser tried to download the avatar from a host literally named `media` and showed a broken image.
- **Drill Instructor silently fell back to static messages** — every LLM failure (missing API key, rejected base URL, provider error, empty reply) was swallowed and the coach posted the static `"{persona}: nice work…"` template, which read as "the persona change isn't applied" / "the messages aren't AI". `generate_message` now returns the failure reason and the tasks store it in `config.last_error`, which the Drill Instructor config UI already shows ("Last error: …"); it clears again on the next successful generation. Also fixed the MiniMax provider preset, which pointed at a hallucinated `api.MiniMax.chat` host - the official OpenAI-compatible endpoint `https://api.minimax.io/v1` (with `MiniMax-M3`) works, including MiniMax subscription (`sk-cp-…`) keys; `<think>…</think>` reasoning blocks that MiniMax M3 embeds in responses are stripped so the coach never posts its internal monologue - and thinking is now disabled outright for MiniMax endpoints (M3's adaptive reasoning otherwise billed the whole 200-token budget and returned *only* a think block); `max_tokens` raised to 1000 for headroom.
- **Stale Drill Instructor state across sessions** — the drill-instructor RTK slice (12 h cache, persisted to `localStorage`) was the only auth-adjacent slice never reset on login/logout/registration, so a previous session's configs/messages could linger ("coach not configured" or an old persona shown after it was changed). It's now reset together with the other slices.
- **"Please refresh" errors on long-open tabs** — the service worker now goes **network-first for everything** (HTML, `/api/*`, static assets) and only touches the cache when the network actually fails, so while the device is online the app is always realtime. Caches are long-lived runtime caches trimmed by entry count instead of being purged on every release (that purge was what broke tabs open across a redeploy: their hashed JS chunks vanished → chunk-load errors). Additionally: a redeployed server that no longer has an old chunk is answered with the cached copy instead of a 404, the frontend checks for service-worker updates hourly + on tab focus and reloads once automatically when one activates, and a global ChunkLoadError handler reloads once as a last-resort safety net (loop-guarded).
- **Menu bar visible on the login screen** — the bottom navigation was only hidden on public pages when no access token existed, so a still-logged-in device landing on `/login` showed the bar. It is now hidden on all public pages (`/`, `/login`, `/signup`, `/logout`, `/password*`) regardless of token state.
- **Profile pictures invisible behind a reverse proxy** — the user/persona serializers built the authenticated picture URLs with `request.build_absolute_uri()`, baking the *internal* request host into the payload (e.g. `http://localhost/api/user/2/picture/` when the proxy rewrites the `Host` header). Browsers on the public origin couldn't fetch that (wrong machine, CSP `connect-src 'self'` blocks it, mixed content), so every avatar silently fell back to the placeholder. The serializers now emit relative paths (`/api/user/<id>/picture/`), which always resolve against the page origin - the authenticated endpoints + nginx `X-Accel-Redirect` delivery are unchanged, and uploads stay non-public.
- **Devices out of sync for hours** — the Redux/RTK Query caches are persisted to `localStorage` and the competitions/workouts lists only refetched when the cache was older than 3 hours (polling likewise every 3 h), so a second device could show a stale (e.g. empty) challenge list long after joining on another device. Mount-refetch and dashboard polling for competitions + workouts now happen at 60-second intervals; the drill-instructor slice (whose stale state read as "the app forgot my activation") refetches after 60 seconds too, and a failed config save now raises a loud alert instead of only a small inline error.
- **PWA scrollbars hidden in standalone mode** — when the app runs installed (`display-mode: standalone`), all scrollbars are hidden for a native-app feel; browser/desktop mode keeps the slim themed scrollbars.
- **Strava link showed a bare "parsing error"** — any non-HTTPError failure in the post-link workout import (`sync_strava` task crash, unreachable worker) produced a 500 HTML page that the frontend couldn't parse. `LinkStravaView` now returns a clean JSON 502 ("linked, but import failed") and logs the traceback. Additionally, the flow can no longer leave with an empty OAuth `state`: the link page never renders/redirects without it (shows a real error if the session expired), the return page reports a missing state properly, and `strava/link/<code>/` (no state) now hits the view as JSON 400 instead of a bare 404 HTML page.
- **Browser push subscription failed with `atob` error** — auto-generated/persisted VAPID public keys were stored in PEM form, but `PushManager.subscribe()` needs the raw 65-byte EC point in base64url. `push_notifications/vapid.py` now normalises every key source (generation, `vapid.json`, env vars) to base64url and rewrites healed `vapid.json` files; PEM env keys keep working. Fixes "Failed to execute 'atob' on 'Window'" on Android/iOS/desktop.
- **Fresh clones could not migrate** — `.gitignore` swallowed all of `src-backend/data/` including `data/db_migrations/` (the runtime migration modules for `competition` / `custom_user` / `workouts` referenced by `MIGRATION_MODULES`), so a fresh clone crashed at `migrate` with "Dependency on app with no migrations". The ignore rule is narrowed and the migration modules are now tracked (`.dockerignore` already shipped them into the image). After pulling this fix on an existing deployment, remove the stale empty `django_data` volume once (`docker volume rm <projekt>_django_data`) so it is re-seeded from the image.
- **Stale Matrix references** — the CHANGELOG still described the removed Matrix integration (homeserver/room config, MXID mentions, `matrix_client`); entries rewritten to match the in-app audit log + push design, with a proper "Removed" note, and matching Matrix leftovers cleaned from `llm_client.py` comments and the workout prompt.
- **Host port exposure** — Postgres is no longer exposed to the host at all (the app reaches it over the internal compose network; use `docker compose exec database psql -U postgres` for manual access), and the debug/monitoring ports (Flower `5555`, gunicorn `8000`, supervisord `9001`) bind to localhost by default (`DEBUG_BIND` env var), fixing collisions with a host-installed Postgres and preventing unauthenticated public exposure on VPS deployments.
- **Config plumbing gaps** — `GARMIN_TOKEN_KEY` was documented in the README but never actually read from the environment: `settings.py` now maps it (falling back to a SECRET_KEY-derived key) and `docker-compose.yml` / `.env.example` pass it through. `render_config_js.py` now also exposes `REACT_APP_VAPID_PUBLIC_KEY` via `window.RUNTIME_CONFIG` as documented (the `/api/push/status/` fallback still covers auto-generated keypairs). `docker-compose.yml` gained a header pointing at the fork repository and OCI `org.opencontainers.image.source` labels on the image and container.
- **Quiet-day nudges** — the Drill Instructor now speaks up on its own when a running competition sees zero workouts in a day.
  - New `DrillInstructorConfig.nudge_on_inactivity` toggle (default on) and `DrillInstructorMessage.kind` (`activity` / `test` / `nudge`) with migration `drill_instructor/0006`.
  - New Celery task `drill_instructor.tasks.post_inactivity_nudges` + `build_inactivity_prompt`: daily 17:10 sweep posts one persona-voiced, group-addressed nudge per quiet competition (idempotent - one per competition per day; skipped as soon as anyone logs a workout). When the config's push toggle is on, the nudge is pushed to every subscribed participant.
  - Beat runs the `DatabaseScheduler`, so migration `drill_instructor/0007` seeds the matching `PeriodicTask` row (the static `beat_schedule` entry in celery.py is documentation-only there).
  - Config UI gains a "Nudge when the group goes quiet" checkbox; the Coach feed labels nudges with a "quiet-day nudge" chip.
- **AI Drill Instructor** — per-competition optional AI coach that comments on every logged workout in a chosen persona voice.
  - New `drill_instructor` Django app: `DrillInstructorPersona`, `DrillInstructorConfig`, `DrillInstructorMessage`.
  - Four built-in global personas (Drill Sergeant, Cheerleader, British Butler, Zen Master) seeded on first start.
  - Owner-only competition settings UI to pick a persona, toggle comment-on-activity and browser push, send a test message, and remove the config.
  - Celery task `post_workout_comment` is enqueued from `competition/scorer.py:trigger_workout_change` after point recalculation.
  - New REST endpoints: `/api/drill-instructor/persona/`, `/api/drill-instructor/config/`, `/api/drill-instructor/message/`, and `POST /api/drill-instructor/config/<id>/test/`.
- **LLM provider configuration** — `OPENAI_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_EMAIL_MODEL` env vars, with the same client reused by the Drill Instructor and the weekly email AI fact. Any OpenAI-compatible provider (OpenRouter, Groq, Together, Mistral, Ollama, …) works via `base_url`.
- **LLM provider preset** — new `llm_provider` Site Settings field (and `LLM_PROVIDER` env var) with a `MiniMax` option that auto-fills `base_url=https://api.MiniMax.chat/v1` and `model=MiniMax-M3`. The provider preset can still be overridden per-field in the admin UI.
- **AI Drill Instructor personalities** — rewrote Drill Sergeant to roast laggards + mock the leader, and added a new "Roast Master" persona (savage but affectionate NBA-banter style). Workout prompt now includes the leader's total points and the gap to the leader so trash-talk personas can reference real standings instead of inventing numbers.
- **Site Settings** — new `site_settings` Django app holding a singleton `SiteSettings` row editable at runtime.
  - Three sections in the UI: **LLM / AI provider**, **Strava**, **SMTP / Outbound Email**.
  - All secrets (`llm_api_key`, `strava_client_secret`, `email_host_password`) are write-only on the API; the read path returns a masked preview.
  - Resolution order is **DB → environment variable** so admin edits take effect without restarting workers.
  - `site_settings/models.py:resolve_llm_settings()` / `resolve_strava_settings()` / `resolve_email_settings()` are the single entry points.
- **First-user-is-admin** — `custom_user/models.py:CustomUser.save()` automatically promotes the very first registered user to `is_staff=True` and `is_superuser=True` inside `transaction.atomic()` with `select_for_update()` to avoid a race.
- **Admin page** at `/admin/site-settings` — React + RTK Query, accessible only to staff (shield icon in top nav).
  - "Manage Personas" button on My Space opens the persona library modal (create / edit / delete; built-in personas can't be deleted).
- **Mobile / PWA**
  - `public/manifest.json` upgraded: `display: standalone`, `orientation: portrait`, `theme_color: #0c4a6e`, SVG icons (192, 512, **maskable**), `start_url` + `scope`.
  - `public/icon-192.svg`, `public/icon-512.svg`, `public/maskable-icon.svg`.
  - `public/sw.js` service worker: network-first everywhere (HTML, `/api/*`, static assets) with the cache used purely as offline fallback, dedicated `/offline.html` page, push notification handler.
  - `public/index.html` gains `viewport-fit=cover`, `apple-mobile-web-app-capable`, `apple-mobile-web-app-status-bar-style: black-translucent`, and iOS safe-area CSS.
  - `src/utils/bottomNav.js` — mobile-only bottom tab bar (Home, Compete, **Log** FAB, Me/Admin) with safe-area padding.
  - `utils/miscellaneous.js:PageWrapper` adds `pb-24 md:pb-6` so content clears the bottom nav.
  - `forms/basicComponents.js` — icon-only buttons enforce `min-h-[44px] min-w-[44px]`; `FormInput` emits `inputMode="decimal"` / `"email"` and `enterKeyHint` for mobile keyboards.
  - `App.js` — `MySpace`, `Competition`, `AdminSettings` lazy-loaded with `<Suspense>` so the initial bundle stays small.
- **Browser push notifications**
  - New `push_notifications` Django app: `PushSubscription` model, subscribe/unsubscribe/status endpoints, VAPID keypair management with auto-generation persisted to `DATA_DIR/vapid.json` (mode `0o600`).
  - Optional per-competition `send_push_on_activity` toggle on `DrillInstructorConfig`. The Drill Instructor Celery task fans out via `pywebpush` to every subscribed device of the participant.
  - `index.js` exports `subscribeToPush()` / `unsubscribeFromPush()` helpers. "Enable browser notifications" button in the Site Settings form. `REACT_APP_VAPID_PUBLIC_KEY` injected via `window.RUNTIME_CONFIG`.
- **Security & performance audit** (full pass over the changes above):
  - SSRF guard on the LLM base URL (HTTPS required; literal-loopback allowed for self-hosted dev; private/loopback/link-local/multicast/reserved DNS resolutions blocked).
  - Push-subscribe endpoint refuses to hijack another user's endpoint with a `409 Conflict`.
  - Built-in persona writes locked to staff to prevent prompt-injection via the `system_prompt`.
  - Email subject stripped of CR/LF to defeat SMTP header injection.
  - Drill Instructor test message body capped at 1000 chars.
  - Push-notification `notificationclick` restricted to same-origin URLs (open-redirect fix).
  - Sentry request context redacts passwords and secrets before reporting.
  - Persisted Redux state scrubs the same allow-list before writing to `localStorage`.
  - `_user_rank()` rewritten to use three small queries instead of a Python loop.
  - Push fan-out parallelised with `ThreadPoolExecutor`.
  - Pre-existing bug `trigger_recalc_points` (missing parentheses) in `competition/scorer.py:156` fixed.
  - Resource Timing cache added to `baseQueryWithReauth.js`.

### New dependencies
- `pywebpush>=2.0.0` (Web Push delivery).
- `py_vapid` (VAPID keypair generation).
- `requests` was already present; used by `pywebpush`.

### New env vars
- `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` (auto-generated if unset).
- `LLM_BASE_URL`, `LLM_MODEL` (default `gpt-4o-mini`), `LLM_EMAIL_MODEL` (default `gpt-4o`).

### New database tables (auto-created via `makemigrations`)
- `drill_instructor_drillinstructorpersona`, `drill_instructor_drillinstructorconfig`, `drill_instructor_drillinstructormessage`.
- `site_settings_sitesettings` (singleton row, pk = 1).
- `push_notifications_pushsubscription`.

### New API endpoints
- `GET/PUT /api/site-settings/` (admin only).
- `GET/POST/PATCH/DELETE /api/drill-instructor/persona/`.
- `GET/POST/PATCH/DELETE /api/drill-instructor/config/`.
- `GET /api/drill-instructor/message/`.
- `POST /api/drill-instructor/config/<id>/test/` (competition owner).
- `GET /api/push/status/`, `POST /api/push/subscribe/`, `POST /api/push/unsubscribe/`.

### New Django admin entries
- `Site Settings` (singleton).
- `Drill Instructor Persona`, `Drill Instructor Config`, `Drill Instructor Message`.
- `Push Subscription`.

### Frontend routes / components
- `/admin/site-settings` → `AdminSettings` (lazy).
- "Manage Personas" button on My Space opens `DrillInstructorPersonaModal`.
- "AI Drill Instructor" button on every competition (owner only) opens `DrillInstructorConfigForm`.
- Bottom navigation on small screens.
- New RTK Query slices: `drillInstructorApi`, `siteSettingsApi`, `pushApi`.

### Migration notes
- `drill_instructor/0001_initial.py` and `site_settings/0002_*` were generated by `makemigrations` and committed.
- `site_settings/0001_initial.py` lives in source because the new app uses source-tree migrations (not the runtime redirect that the older apps use).
- `drill_instructor` migrations live in source for the same reason.
- `push_notifications` migrations live in source for the same reason.

### Files added
```
src-backend/drill_instructor/{__init__,apps,models,serializers,views,admin,tasks,
                              llm_client,seed,migrations/*}.py
src-backend/site_settings/{__init__,apps,models,serializers,views,admin,
                          migrations/*}.py
src-backend/push_notifications/{__init__,apps,models,serializers,views,admin,
                               sender,vapid,migrations/*}.py
src-frontend/public/{icon-192.svg,icon-512.svg,maskable-icon.svg,sw.js,offline.html}
src-frontend/src/pages/AdminSettings.js
src-frontend/src/forms/{drillInstructorConfigForm,drillInstructorPersonaModal,
                        siteSettingsForm}.js
src-frontend/src/utils/reducers/{drillInstructorSlice,siteSettingsSlice,pushSlice}.js
src-frontend/src/utils/bottomNav.js
```

### Security notes
- All secrets are write-only on the REST API; reads return masked previews.
- SSRF protection on the outbound admin-controlled LLM base URL.
- Push subscriptions are scoped to the authenticated user; cross-user hijacking returns `409 Conflict`.
- Built-in persona writes restricted to staff.
- VAPID private key on disk is `chmod 0o600`.
- SMTP subject stripped of CR/LF.
- Push-notification `notificationclick` refuses cross-origin URLs.

### Known gaps (not fixed in this release)
- `SECRET_KEY`, `ALLOWED_HOSTS`, `CORS_ALLOW_ALL_ORIGINS` defaults in `settings.py` are unchanged.
- JWT tokens live in `localStorage` (XSS-exfiltrable). Moving to httpOnly cookies would be a larger refactor.
- `api_rate_limiter` is per-process; multi-worker deployments need Redis-backed counters.
- LLM, Strava and SMTP secrets are stored plaintext in `site_settings_sitesettings`. Encryption at rest would need a key-management story.
- `CustomUser.get_strava_auth_url` still embeds the user `pk` in the Strava `redirect_uri`; a signed state token would be safer.
---

## Fork changes (bandulix/workout_challenge), 2026-07
The following changes were made in the fork on top of the state above
(original project: vanalmsick/workout_challenge, SSPL v1 - see LICENSE and NOTICE).

### Added
- **Drill Instructor persona identities** — `DrillInstructorPersona.tagline`, `.avatar`, `.theme_color` (+ migration `drill_instructor/0004_persona_identity`). Built-in personas seeded with taglines/colours; avatar artwork (10 hand-crafted SVGs) ships in `src-frontend/public/personas/`. Persona serializer validates artwork key vs. single emoji and hex colour; message serializer is enriched with persona/competition/athlete/workout-summary fields; message list is filterable by `?competition=`.
- **Coach page** (`/coach`, lazy-loaded): persona hero card with latest message speech bubble, live "coach wire" chat feed with day separators, persona roster with detail modal, platform-aware push opt-in card (iOS Add-to-Home-Screen guidance, Android `beforeinstallprompt`).
- **Coach's Corner** on the competition page (latest messages + owner setup CTA).
- **Profile picture upload** — `CustomUser.profile_picture` `ImageField` (+ migration `custom_user/0004`), 5 MB / image-only validation, `MEDIA_ROOT` in the data volume, nginx `/media/` location, old files auto-deleted on replacement. Editable avatar component on the dashboard and in the Me sheet.
- **Garmin Connect import** (parallel to Strava): `custom_user/garmin.py` with Fernet-encrypted token storage (`GARMIN_TOKEN_KEY` override, password never stored), `Workout.garmin_id` (+ migrations `custom_user/0005`, `workouts/0002`), `POST /api/garmin/link|unlink`, `GET /api/garmin/sync` (hourly), daily beat task at 04:54, ~60 activity-type mappings, Settings UI section and a "Re-Sync with Garmin" button.
- **Theme system** — `utils/theme.js` with light/dark/system modes, class-based `.dark`, boot script in `index.html` preventing flash-of-wrong-theme, toggle in the Me sheet.
- **PWA assets** — PNG icons (192/512/**maskable**/apple-touch) and monochrome Android notification badge generated as volt-bolt artwork; self-hosted fonts (Inter variable + Archivo Black) in `public/fonts/`; manifest app shortcuts ("Log a workout", "Coach"); service worker bumped to `wc-v2` caching fonts + persona artworks and showing persona icons in push notifications.
- `Pillow>=10.0.0`, `garminconnect>=0.2.0`, `cryptography>=41.0.0` dependencies.

### Changed
- **Full visual redesign ("volt/ink")** — tailwind theme extended (brand palette, display font, glow shadows, animations); all shared primitives (BoxSection, PageWrapper, Modal, buttons, inputs) restyled; public/auth pages re-themed (dark hero with persona strip); dashboard reordered (My Workouts directly under the welcome block); 30-day stats + personal goals redesigned as mini-cards; streak calendar replaced by a compact Streak Card (week streak, current-week dots, WHO 150-min bar).
- **Navigation** — top `NavMenu` removed entirely; dark bottom navigation (floating dock on desktop) with the Coach persona avatar at centre; "Me" bottom sheet hosting Settings, Goal Equalizer, theme toggle, Help, Admin and Logout; competition picker bottom sheet.
- **Push payloads** now carry persona icon/badge/tag; subscribe flow reads the VAPID key from `/api/push/status/`.
- nginx: `/media/` location + 120 s API proxy timeouts (Garmin SSO roundtrip).

### Removed
- First-login tutorial (`HowToScreen`) and the `?welcome=` onboarding chain; registration no longer sets the welcome flag.
- Legacy "Manage Personas / Goal Equalizer / Settings" buttons from the welcome block (moved to Coach page / Me sheet).
- Broken `critters-webpack-plugin` (build failed with "Could not find HTML asset" on CRA 5 / webpack 5); critters dev-dependencies dropped.
- `Dashboard.css`, `utils/navMenu.js` (dead after redesign).
- **Matrix integration** — the Drill Instructor's original Matrix-room posting (homeserver / access token / room id config, `CustomUser.matrix_user_id`, MXID mention rewriting, `matrix_client.py`) was dropped in favour of the in-app audit log + web push; migration `drill_instructor/0003_drop_matrix_fields`.

### Fixed
- Drill-persona seeder survives boots before migrations are applied (was crashing the container's entrypoint in a restart loop).
- Missing migrations committed: `custom_user/0003` (`RecalcRequest` table), plus all migrations listed above.
- Dark-mode table row borders defaulted to `currentColor` (rendered as white lines); all separators now explicit subtle colours.

### Security (audit, 2026-07-31)
- **CRITICAL**: `my_competitions`/`my_teams` made read-only in `CustomUserSerializer` - closed a mass-assignment hole that let any user join any competition/team via `PATCH /api/user/me/`, bypassing join codes.
- **CRITICAL**: password changes via `PATCH /api/user/me/` now hash via `set_password()` - the default DRF `update()` had stored plaintext passwords.
- **HIGH**: persona IDOR closed - custom personas can only be edited/deleted by their creator or staff (was: any user, enabling cross-competition prompt injection).
- **HIGH**: other users' `garmin_email`, goals, scaling factors, competition/team rosters and settings no longer exposed to co-participants (`PRIVATE_FIELDS` omit list).
- **HIGH**: Strava linking now uses a signed, 10-minute OAuth `state` token (`/api/strava/state/`) binding the flow to the initiating session (login-CSRF protection).
- **MEDIUM**: DRF throttling enabled - baseline anon/user buckets plus strict `auth` (30/h) on token obtain/refresh + password reset and `join` (60/h) on competition joins.
- **MEDIUM**: registration throttle now keys on the LAST `X-Forwarded-For` entry (first entries are spoofable).
- **MEDIUM**: competition join codes use `secrets` (CSPRNG) instead of `random`.
- **MEDIUM**: password reset now blacklists outstanding refresh tokens, sends mail asynchronously (kills the SMTP timing oracle), returns a uniform error, and validates password strength (as do registration and password changes).
- **LOW**: `organizer_assigns_teams` enforced in join/create team views; email changes reset `is_verified`; `JoinTeamView` rejects non-numeric ids; public usernames no longer derived from the email local-part; nginx security headers fixed for `/media/` + `/apistatic/` (inheritance no longer broken by `add_header`).
- `requirements.txt` malformed `py-vapid…Pillow` line fixed.

### Performance (audit, 2026-07-31)
- Initial JS bundle **250 kB → 143 kB gzip (-43%)**: Sentry SDK and React Query devtools only load when needed (dynamic imports).
- `lodash` full-package imports replaced with per-method imports on the dashboard and competition pages.
- DB indexes: `Workout (user, start_datetime)` (per-workout save lookups + dashboards) and `DrillInstructorMessage (config, posted_at)` (coach feed) - new migrations `workouts/0003`, `drill_instructor/0005`.
- nginx: content-hashed `/static/` assets cached 30 d, personas/fonts 7 d, HTML shell never cached; security headers preserved on all locations (see Security).

### Added (2026-07-31)
- **Registration invite token** - when `REGISTRATION_TOKEN` is set (env, git-ignored), new signups must provide the token (`invite_token` field, constant-time comparison, field-level error). Unset = open registration (backwards compatible). Registration form gained the Invite Token input.
