# Workout Challenge

> ### ⚠️ This is a fork
> **Original project:** [vanalmsick/workout_challenge](https://github.com/vanalmsick/workout_challenge) — Copyright © 2025 [github.com/vanalmsick](https://github.com/vanalmsick).  
> This fork is maintained at [bandulix/workout_challenge](https://github.com/bandulix/workout_challenge).  
> Both are licensed under the **Server Side Public License v1 (SSPL)** — see [LICENSE](LICENSE), [NOTICE](NOTICE), and [CHANGELOG.md](CHANGELOG.md).

**Your crew. Your coach. Your trail.** — The self-hosted fitness rivalry that talks back.

<p align="center">
  <a href="docs/imgs/preview-mobile-myspace-dark.png"><img src="docs/imgs/preview-mobile-myspace-dark.png" width="210" alt="Home"></a>
  <a href="docs/imgs/preview-mobile-coach-dark.png"><img src="docs/imgs/preview-mobile-coach-dark.png" width="210" alt="Coach"></a>
  <a href="docs/imgs/preview-mobile-competition-dark.png"><img src="docs/imgs/preview-mobile-competition-dark.png" width="210" alt="Compete"></a>
</p>
<p align="center"><i>Home · Coach · Compete</i></p>

<p align="center">
  <a href="docs/imgs/preview-myspace-dark.png"><img src="docs/imgs/preview-myspace-dark.png" width="760" alt="Desktop Home"></a>
</p>
<p align="center"><i>Desktop Home</i></p>

## Features

- **AI Coach** — comments on every workout in your crew's persona, remixes workout photos, and runs a weekly coach vote.
- **The Daily Call & Squad Boost** — one daily adaptive move tuned to your readiness, plus 48h co-op crew quests.
- **Challenges, Expeditions & Skiwoche** — shared routes, live leaderboards, head-to-head duels, and one-tap shareable recap cards.
- **Any Watch** — sync Strava, Garmin Connect, or Apple Health / Google Health Connect via self-hosted [Open Wearables](https://github.com/the-momentum/open-wearables) (`--profile health`).
- **Self-hosted PWA + Android APK** — deploy with Docker Compose, install as a PWA on any phone, or sideload the Android APK.

## Quick Start

```bash
git clone https://github.com/bandulix/workout_challenge.git && cd workout_challenge
cp .env.example .env   # set SECRET_KEY, POSTGRES_PASSWORD, FLOWER_PASSWORD (and DEBUG=true locally)
docker compose up -d
```

Wait ~30s for migrations, then seed a demo challenge and workouts:

```bash
docker compose exec workoutchallenge python manage.py add_dummy_data
```

Open **http://localhost** (or your configured `MAIN_HOST` / `APP_PORT`) and sign in with `user1@admin.local` / `password` (staff; `user2@admin.local` and `user3@admin.local` share the same password).

> **Production:** keep `DEBUG=false`, put a TLS reverse proxy in front (`APP_BIND=127.0.0.1`), and set `MAIN_HOST` / `HOSTS` to your HTTPS origin.  
> **Image:** [`ghcr.io/bandulix/workout_challenge`](https://github.com/bandulix/workout_challenge/pkgs/container/workout_challenge) · **Health sync:** `docker compose --profile health up -d` · **Backups:** `scripts/backup.sh`.

## Develop / Test

```bash
# Backend (SQLite + in-memory cache — no Docker required)
cd src-backend
python manage.py test --settings=workout_challenge.test_settings
ruff check .

# Frontend
cd src-frontend
npm test && npx eslint src
```

Further documentation lives in [docs/](docs/) (including [readiness](docs/readiness.md), [security & backups](docs/security-secrets-and-backups.md), and [roadmap](docs/expedition-product-roadmap.md)).  
Full release history and fork changes: [CHANGELOG.md](CHANGELOG.md).

---

Licensed under [SSPL v1](LICENSE). Fork and third-party notices: [NOTICE](NOTICE).
