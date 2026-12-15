# infra

Deployment manifests. Nothing here is required to run Sigil locally —
`docker compose up` from the repository root is enough. These files exist so a
production deployment is a copy-and-edit rather than a guess.

| Path | What it is |
|---|---|
| `fly/api.toml` | Fly.io app for the FastAPI service |
| `fly/worker.toml` | Fly.io app for the ARQ worker (no public ports) |
| `fly/web.toml` | Fly.io app for the Next.js server |
| `docker-compose.prod.yml` | Overlay for the root compose file: no bind mounts, no published database ports, restart policies, resource limits |

## The one thing that is easy to get wrong

**Put the web and the API on the same registrable domain** — `sigil.example` and
`api.sigil.example`, not `sigil.example` and `sigil-api.fly.dev`. The session
cookie is `SameSite=Lax`, which a browser will not send across sites. Sign-in,
the garage and API keys all stop working if these are unrelated hosts, while
everything public keeps working, so the failure looks mysterious.

## Checklist

See **Before going live** in the [README](../README.md).
