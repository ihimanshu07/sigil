# Sigil

Turn any GitHub profile into a collectible player card rated out of 99, race two
profiles head to head, and climb a weekly league.

Scout a handle, and Sigil reads that account's public GitHub activity, scores it
across six stats, and draws a neon-sunset trading card you can embed in a README,
share as an image, or race against a rival. Every number on the card is explained
on the [methodology page](#methodology) — the whole formula is public.

> **Not affiliated with GitHub or any game studio.** The look is an original
> neon-sunset design. No logo, font, name, character, artwork or text from any
> game is used anywhere in this project.

---

## Contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Environment variables](#environment-variables)
- [Methodology](#methodology)
- [The API](#the-api)
- [Project layout](#project-layout)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)
- [Licence](#licence)

---

## What it does

| | |
|---|---|
| **Card** | `/{username}` — a shield-shaped card with a rating out of 99, a tier (1–5 stars), an archetype, six stats and a stylised portrait. Three tabs: CARD, DATA (every sub-metric, percentile and twelve-week trend) and AWARDS. |
| **Head to head** | `/versus/{a}/{b}` — six sectors, one per stat, revealed in sequence. Optional watch-together rooms over WebSockets, where the server owns the clock so both viewers see the same sector at the same moment. |
| **Weekly league** | `/league` — points for rating gained and races won, reset every Monday 00:00 UTC. Global, by country, by organization or by language, with season history. |
| **Garage** | `/garage` — signed-in users keep the cards they collect and the rivals they race. `read:user` scope only. |
| **Embeds** | `/card/{username}.png` and `/badge/{username}.svg`, cached an hour with a day of stale-while-revalidate, in three sizes and any livery. |
| **API** | Versioned under `/api/v1`, OpenAPI-documented at `/docs`, with optional keys for higher limits. |

---

## Architecture

```mermaid
flowchart TB
    subgraph browser["Browser"]
        UI["Next.js App Router<br/>React 19 · Tailwind"]
    end

    subgraph edge["Next.js server"]
        RSC["Server components<br/>card · league · versus"]
        OG["Image routes<br/>Satori → resvg → PNG"]
    end

    subgraph api["FastAPI"]
        REST["REST /api/v1<br/>+ OpenAPI"]
        WS["WebSocket<br/>live race rooms"]
        SCORE["Scoring engine<br/>one module per stat"]
        GH["GitHub client<br/>GraphQL + REST, ETags"]
    end

    subgraph work["ARQ worker"]
        JOBS["refresh_profile<br/>weekly snapshots<br/>population rebuild<br/>season rollover"]
    end

    subgraph data["State"]
        PG[("PostgreSQL<br/>profiles · snapshots<br/>matches · league")]
        RD[("Redis<br/>cache · rate limits<br/>queue · live rooms")]
    end

    GITHUB["GitHub API"]

    UI --> RSC
    UI -->|"fetch"| REST
    UI -.->|"watch together"| WS
    RSC --> REST
    OG --> REST
    REST --> SCORE
    SCORE --> GH
    GH --> GITHUB
    REST --> PG
    REST --> RD
    WS --> RD
    REST -->|"enqueue"| RD
    RD -->|"dequeue"| JOBS
    JOBS --> SCORE
    JOBS --> PG
```

**The read path is layered so nobody waits on GitHub.** A fresh snapshot in
Postgres is served immediately; a stale one is served immediately *and* a
refresh is queued; only a profile nobody has ever scouted blocks on the GitHub
API. That is what keeps the app usable inside GitHub's rate limits.

**The card is drawn once, in two places, from one source.** `web/lib/card-art.ts`
holds the shield geometry and generates the SVG for the frame, the portrait and
the stars. The in-page React card and the Satori PNG both consume it, so the
picture on screen and the picture in a README cannot drift apart.

---

## Quick start

### With Docker (everything)

```bash
git clone <your-fork> sigil && cd sigil
cp .env.example .env
#   Edit .env and set GITHUB_TOKEN — see below. Nothing else is required.
docker compose up --build
```

| Service | URL |
|---|---|
| Web | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

Migrations run automatically when the `api` container starts.

Then seed some cards:

```bash
# 20 real GitHub profiles. Needs GITHUB_TOKEN.
docker compose exec api python /srv/scripts/seed.py

# Or, with no GitHub credentials at all: 20 synthetic profiles with
# twelve weeks of history, enough to exercise every page.
docker compose exec api python /srv/scripts/seed.py --demo
```

> **`GITHUB_TOKEN` is required for live scouting.** GitHub's GraphQL API
> rejects unauthenticated requests even for public data, so without a token
> every scout fails with `github_unavailable`. A **classic personal access
> token with no scopes ticked** is enough — Sigil only reads public data.
> Create one at <https://github.com/settings/tokens>. Use `--demo` seeding if
> you want to see the app working before you make one.

### Ports already taken?

Every published port is configurable, so Sigil can sit alongside other projects:

```bash
DB_HOST_PORT=55433 REDIS_HOST_PORT=56379 API_HOST_PORT=8010 WEB_HOST_PORT=3010 \
  docker compose up
```

Set the same values in `.env` to make them stick, and update `PUBLIC_API_URL`,
`PUBLIC_WEB_URL` and `CORS_ORIGINS` to match.

### Without Docker

You will need Python 3.12, Node 22, PostgreSQL 16 and Redis 7.

```bash
# API
cd api
python -m venv .venv && . .venv/Scripts/activate   # or .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
python ../scripts/dev_api.py --port 8000 --reload

# Web, in another terminal
cd web
npm install
npm run dev

# Worker, in a third
cd api && arq worker.main.WorkerSettings
```

`scripts/dev_api.py` exists because uvicorn forces a Proactor event loop on
Windows, which the psycopg async driver refuses; the script runs the server on a
selector loop instead. On Linux and macOS, plain `uvicorn app.main:app` works too.

---

## Environment variables

Copy `.env.example` to `.env`. Comments there must stay on their own line —
Docker Compose's `env_file` parser does not strip trailing comments.

| Variable | Default | What it does |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `staging` or `production`. Production tightens cookie flags and hides tracebacks. |
| `SECRET_KEY` | — | **Set this in production.** Signs session cookies and derives rate-limit buckets. 32+ random characters. |
| `GITHUB_TOKEN` | — | **Required for scouting.** A classic PAT with no scopes. |
| `GITHUB_OAUTH_CLIENT_ID` / `_SECRET` | — | Optional. Without them the site works, but sign-in, the garage and API keys are unavailable. |
| `GITHUB_OAUTH_REDIRECT_URI` | `…/api/v1/auth/github/callback` | Must match the OAuth app exactly. |
| `GITHUB_OAUTH_SCOPES` | `read:user` | The default scope. The extra scope for private contribution counts is requested separately, only when a user opts in. |
| `POSTGRES_*` / `DATABASE_URL` | `sigil@db:5432/sigil` | Either the parts or one URL. A bare `postgresql://` URL is upgraded to asyncpg automatically. |
| `REDIS_*` / `REDIS_URL` | `redis:6379/0` | Cache, rate limits, job queue and live rooms. Every use fails open: a dead Redis degrades the app, it does not break it. |
| `PUBLIC_WEB_URL` / `PUBLIC_API_URL` | `localhost:3000` / `:8000` | Used to build share URLs and embed URLs. |
| `CORS_ORIGINS` | `http://localhost:3000,…` | Comma-separated browser origins allowed to call the API. |
| `DB_HOST_PORT`, `REDIS_HOST_PORT`, `API_HOST_PORT`, `WEB_HOST_PORT` | `5432`, `6379`, `8000`, `3000` | Published ports, for Docker Compose only. |
| `SCOUT_CACHE_TTL_SECONDS` | `21600` | How long a snapshot is served before a refresh is queued. |
| `GITHUB_CACHE_TTL_SECONDS` | `3600` | Raw GitHub responses, ETag-validated where REST allows. |
| `CARD_CACHE_MAX_AGE` / `CARD_STALE_WHILE_REVALIDATE` | `3600` / `86400` | `Cache-Control` on `/card` and `/badge`. |
| `RATE_LIMIT_PER_IP_PER_MINUTE` | `30` | General limit. |
| `RATE_LIMIT_SCOUT_PER_IP_PER_HOUR` | `20` | Scouting is limited separately: it costs GitHub quota. |
| `RATE_LIMIT_DEFAULT_API_KEY_PER_HOUR` | `1000` | Per-key limit. |
| `SCORE_WEIGHT_*` | see below | The six stat weights. Normalised at load, so they need not sum to 1. |
| `SCORE_MIN_POPULATION` | `50` | Below this, percentiles come from the bundled reference distribution rather than measured data. |
| `SENTRY_DSN` | — | Optional error reporting. |

**No secret is ever sent to the browser.** The only variables baked into the
client bundle are `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_SITE_URL`.

---

## Methodology

The full formula is published at `/methodology` and as JSON at
`/api/v1/methodology`. Both are generated from the same config the engine uses,
so they cannot drift. The short version:

### The six stats

| Code | Name | What it reads | Default weight |
|---|---|---|---|
| **DRV** | Drive | Capped daily contributions, active weeks and days, longest streak, how evenly the year is spread | 22% |
| **GUN** | Gunplay | Merged pull requests, how many landed in repositories you do not own, merge rate, size balance | 20% |
| **STL** | Stealth | Reviews given, distinct repositories reviewed, issues opened, discussion replies | 15% |
| **HST** | Heist | Largest project, deepest history, substantial repositories owned, languages, codebases contributed to | 15% |
| **RPT** | Reputation | Stars, top-repository stars, followers, forks — all log-compressed | 16% |
| **CHA** | Charisma | Issues others open on your repositories, sponsors, discussions started, account age, gists, organizations | 12% |

`rating = round(Σ stat × weight)`, each stat and the rating on a 0–99 scale.

### How a raw number becomes a score

Every sub-metric is converted to a **percentile rank against the scored
population**, not against an absolute target. Heavy-tailed metrics — stars,
followers, forks — are `log1p`-compressed first, so one famous repository cannot
swamp everything else: each tenfold increase is worth a similar step. Below
`SCORE_MIN_POPULATION` profiles, a bundled reference distribution stands in, and
measured breakpoints are blended over it as they become available.

### Anti-gaming

A rating you can inflate with a shell script is not a rating, so the engine
refuses to count: more than 20 contributions from any single day; repositories
under 12 KB or with no stars; forks you never changed; pull requests nobody
reviewed, beyond a cap; reviews confined to one repository; a follower count with
nothing published behind it; burst-then-silence patterns; and bot accounts, which
are not rated at all. Each rule and its exact penalty is listed on the
methodology page.

### Tiers

| Stars | Tier | Rating |
|---|---|---|
| ★☆☆☆☆ | Rookie | 0–39 |
| ★★☆☆☆ | Hustler | 40–59 |
| ★★★☆☆ | Rising | 60–74 |
| ★★★★☆ | Notorious | 75–89 |
| ★★★★★ | Kingpin | 90–99 |

Archetypes (Night Coder, Review Paladin, Bug Slayer, Streak Keeper, Polyglot,
Merge Master) describe the *shape* of a profile rather than its size, so a
Rookie and a Kingpin can share one.

---

## The API

Versioned under `/api/v1`, JSON throughout, OpenAPI at `/docs` and
`/openapi.json`. Public reads need no credentials.

```bash
curl http://localhost:8000/api/v1/cards/torvalds
curl http://localhost:8000/api/v1/versus/torvalds/sindresorhus
curl -H "X-API-Key: sgl_…" http://localhost:8000/api/v1/scout/torvalds
```

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/scout/{username}` | Scout a profile; queues a refresh when stale |
| `GET` | `/api/v1/cards/{username}` | The stored card |
| `GET` | `/api/v1/cards/{username}/history` | Weekly snapshots, up to 52 |
| `DELETE` | `/api/v1/cards/{username}` | Remove a card (own profile) |
| `GET` | `/api/v1/versus/{a}/{b}` | Race two profiles |
| `POST` | `/api/v1/versus` | Same, with a body; `live: true` opens a room |
| `WS` | `/api/v1/versus/live/{room}` | Follow a live reveal |
| `GET` | `/api/v1/awards/{username}` | Awards with progress |
| `GET` | `/api/v1/league` | Weekly standings; `scope=global\|country\|org\|language` |
| `GET` | `/api/v1/league/seasons` | Season history |
| `GET` | `/api/v1/themes` | Liveries and their unlock conditions |
| `GET` | `/api/v1/methodology` | The whole formula as JSON |
| `GET` | `/api/v1/stats` | Site totals |
| `GET` | `/api/v1/garage` | Saved cards and rivals (session) |
| `GET` / `POST` / `DELETE` | `/api/v1/keys` | API keys (session) |
| `GET` | `/badge/{username}.svg` | Dynamic README badge |
| `GET` | `/health` | Database, cache and GitHub rate-limit state |

Errors share one envelope:

```json
{ "error": { "code": "profile_not_found", "message": "…", "context": {} } }
```

Every response carries `X-RateLimit-Limit` and `X-RateLimit-Remaining`; a `429`
adds `Retry-After`.

### Embeds

```markdown
![Sigil card](http://localhost:3000/card/torvalds.png)
![Sigil rating](http://localhost:8000/badge/torvalds.svg)
```

The card takes `?size=card|social|portrait` (512×775, 1200×630, 1080×1350) and
`?theme={slug}`.

---

## Project layout

```
.
├── api/                  FastAPI application
│   ├── app/
│   │   ├── api/          Routes (v1), dependencies, presenters
│   │   ├── awards/       Award catalogue and evaluation
│   │   ├── core/         Config, database, cache, logging, errors
│   │   ├── github/       GraphQL + REST client, normalisation
│   │   ├── models/       SQLAlchemy models (13 tables)
│   │   ├── scoring/      The engine: one module per stat
│   │   ├── services/     Scout, versus, league, auth, rate limits
│   │   └── themes/       Livery JSON — a new theme needs no code
│   ├── alembic/          Migrations
│   └── tests/            313 tests
├── worker/               ARQ jobs and schedules
├── web/                  Next.js App Router
│   ├── app/              Routes, image routes, sitemap, robots
│   ├── components/       Card, charts, tabs, versus board
│   ├── lib/              API client, card geometry, themes, helpers
│   ├── assets/fonts/     Oswald and Barlow (SIL Open Font License)
│   └── tests/            Unit (vitest) and end-to-end (playwright)
├── scripts/              dev_api.py, seed.py
├── infra/                Deployment manifests
└── docker-compose.yml
```

### Adding a livery

Drop a JSON file in `api/app/themes/`. It is picked up on the next start, served
by `/api/v1/themes`, and rendered by both the in-page card and the PNG. No code
changes, in either half of the stack.

### Adding a stat

Add a module in `api/app/scoring/modules/` exporting `CODE`, `NAME`,
`WEIGHT`, `SUB_METRIC_WEIGHTS` and `score(metrics, distribution)`, register it in
`registry.py`, and add a weight to `.env`. The methodology page, the API schema
and the card all read from the registry.

---

## Development

```bash
# API
cd api
ruff check app tests ../worker ../scripts   # lint
ruff format app tests ../worker             # format
pytest -q                                   # tests
alembic revision --autogenerate -m "…"      # new migration
alembic upgrade head

# Web
cd web
npm run dev        # dev server
npm run typecheck  # tsc --noEmit
npm run lint
npm test           # unit tests
npm run e2e        # end to end, against a running stack
```

---

## Testing

| Suite | What it covers | How to run |
|---|---|---|
| **Scoring unit tests** | Every stat module, the scale, tiers, archetypes, normalisation, the population model. 97% line coverage on `app/scoring`. | `cd api && pytest tests -q` |
| **API integration tests** | The real app over an in-memory SQLite database with a stubbed GitHub: routing, error envelopes, auth boundaries, embeds. No services needed. | `cd api && pytest tests/test_api_integration.py -q` |
| **Web unit tests** | Card geometry, the theme fallback, display helpers. | `cd web && npm test` |
| **End to end** | Scout → card → share, plus the race, the league and the error states. Runs against `docker compose`. | `cd web && npx playwright test` |

CI runs all four on every push and pull request, builds all three images, and
gates the scoring engine at 80% coverage.

---

## Deployment

The three images are plain and portable: nothing in them assumes a particular
host.

### Fly.io

```bash
fly launch --no-deploy --dockerfile api/Dockerfile --name sigil-api
fly postgres create --name sigil-db && fly postgres attach sigil-db -a sigil-api
fly redis create --name sigil-redis   # then set REDIS_URL

fly secrets set -a sigil-api \
  SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" \
  GITHUB_TOKEN=ghp_… \
  GITHUB_OAUTH_CLIENT_ID=… GITHUB_OAUTH_CLIENT_SECRET=…

fly deploy -a sigil-api --dockerfile api/Dockerfile
fly deploy -a sigil-worker --dockerfile worker/Dockerfile
fly deploy -a sigil-web --dockerfile web/Dockerfile \
  --build-arg NEXT_PUBLIC_API_URL=https://api.sigil.example
```

### Railway

Create three services from this repository, each with its own Dockerfile path
(`api/Dockerfile`, `worker/Dockerfile`, `web/Dockerfile`), add the Postgres and
Redis plugins, and copy the variables from the table above. Railway injects
`DATABASE_URL` and `REDIS_URL`, both of which Sigil reads directly.

### Before going live

- [ ] `SECRET_KEY` is random and secret, not the value from `.env.example`.
- [ ] `ENVIRONMENT=production`, so cookies are `Secure` and tracebacks are hidden.
- [ ] `GITHUB_TOKEN` is set, or scouting will not work at all.
- [ ] `CORS_ORIGINS` lists only your real web origin.
- [ ] `GITHUB_OAUTH_REDIRECT_URI` matches the OAuth app exactly.
- [ ] **Web and API share a registrable domain** — `sigil.example` and
      `api.sigil.example`, not two unrelated hosts. The session cookie is
      `SameSite=Lax`, which does not travel cross-site.
- [ ] The worker is running. Without it, nothing refreshes and the weekly league
      never rolls over.
- [ ] `alembic upgrade head` has run against the production database.
- [ ] `/health` returns `database: ok` and `redis: ok`.

---

## Licence

[MIT](LICENSE).

Typefaces are **Oswald** and **Barlow**, both under the SIL Open Font License,
bundled in `web/assets/fonts/`. All artwork — the shield, the sunset portrait,
the palms, the award glyphs — is original to this project.

Sigil is not affiliated with, endorsed by, or connected to GitHub or any game
studio. Ratings are computed from public GitHub activity and are a toy, not an
assessment of anybody's worth as an engineer.
