# Contributing to Sigil

Thanks for taking an interest. This is a short document because the project is
small; everything here is a real constraint rather than ceremony.

## Before you start

- **Open an issue first** for anything bigger than a bug fix. A new stat, a new
  page or a change to the scoring weights affects everybody's rating, so it is
  worth agreeing the shape before anybody writes code.
- **Small pull requests get merged.** One change per pull request.

## Getting set up

```bash
cp .env.example .env
docker compose up --build
docker compose exec api python /srv/scripts/seed.py --demo
```

`--demo` builds twenty synthetic profiles with twelve weeks of history, so you
can work on every page without a GitHub token. For live scouting you need
`GITHUB_TOKEN` — a classic personal access token with no scopes ticked.

For a local loop without Docker, see **Development** in the [README](README.md).

## Before you open a pull request

```bash
# API
cd api
ruff check app tests ../worker ../scripts
ruff format --check app tests ../worker
pytest -q

# Web
cd web
npm run typecheck
npm run lint
npm test
npm run build
```

CI runs exactly these, plus the end-to-end suite and three image builds.

## House rules

**The legal line is not negotiable.** No logo, font, name, character, artwork or
text from any game or studio, anywhere — not in code, not in comments, not in
test fixtures, not in a theme file. "Not affiliated with GitHub or any game
studio" stays in the footer of every page. A pull request that breaks this will
be closed rather than revised.

**Scoring changes need tests and a methodology update.** Every stat module has
unit tests and `app/scoring` is gated at 80% coverage. If you change what a
number means, `/api/v1/methodology` must say so — it is generated from the same
config, so usually that is automatic, but check.

**Weights live in config, never in code.** `SCORE_WEIGHT_*` in `.env`. If you
find yourself typing `0.22` into a module, stop.

**Liveries need no code.** A new theme is a JSON file in `api/app/themes/`. If a
theme you want needs a code change, the theme schema is the thing to fix.

**Card geometry has one home.** `web/lib/card-art.ts`. The in-page React card
and the Satori PNG both read from it so they cannot drift. Changing one and not
the other is the bug this file exists to prevent.

**Satori is not a browser.** The PNG renderer supports flexbox and little else —
no `clip-path`, no `filter`, no `mixBlendMode`, and every `div` with more than
one child needs an explicit `display`. Hard geometry goes in an SVG background;
text goes in JSX, where the loaded fonts are. Text inside a background SVG
renders blank, silently.

**Nothing may block on GitHub.** A cached snapshot is served first and a refresh
is queued. Treat the GitHub quota as the scarcest thing in the system.

**The cache fails open.** A dead Redis must degrade the app, never break it. If
you add a cache call, decide what happens when it raises — and it is almost
always "carry on".

**Accessibility is part of the feature.** Colour is never the only signal; every
chart has a table view; animations respect `prefers-reduced-motion`; the card is
an image with a full alt string and its numbers are repeated as text beside it.

**Write comments that explain why.** Not what the line does — why it is that way.
The existing code is the reference for tone.

## Commit messages

Imperative mood, one line, under about 70 characters: `Add STL sub-metric for
discussion replies`. A body is welcome where the *why* needs more room.

## Reporting a bug

Say what you did, what happened, and what you expected. For anything to do with
a rating, include the handle and what `/api/v1/cards/{handle}` returns —
the raw metrics in there usually explain it.

## Security

Do not open a public issue for a security problem. Email the maintainer or use
GitHub's private vulnerability reporting.

## Licence

Contributions are made under the [MIT licence](LICENSE).
