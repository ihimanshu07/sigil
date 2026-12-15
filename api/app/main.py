"""Sigil API.

Mounts the versioned REST API, the health probes and the embeddable badge, and
installs the cross-cutting middleware: structured request logging, friendly
error envelopes and rate-limit headers.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from app.api.deps import client_ip
from app.api.v1 import api_router
from app.api.v1.health import VERSION
from app.api.v1.health import router as health_router
from app.core.cache import close_redis
from app.core.config import settings
from app.core.db import dispose_engine
from app.core.errors import SigilError
from app.core.logging import configure_logging, get_logger
from app.github.client import close_github_client

log = get_logger("sigil.api")

DESCRIPTION = """
Sigil turns a GitHub profile into a rated player card.

* **Six stats** — Drive, Gunplay, Stealth, Heist, Reputation and Charisma, each
  out of 99 and each explained down to its sub-metrics.
* **One rating** — a configurable weighted mean of the six, with five tiers.
* **Full transparency** — `GET /api/v1/methodology` returns the complete
  formula, every weight and every anti-gaming rule.

### Authentication
Most endpoints are public. Send an API key as `X-API-Key` or
`Authorization: Bearer <key>` to get a per-key hourly quota instead of the
per-IP one. Garage and key management need a GitHub sign-in.

### Rate limits
Per IP by default. Scouting a profile that is not cached spends shared GitHub
quota, so it carries a tighter hourly budget. Responses carry
`X-RateLimit-Limit` and `X-RateLimit-Remaining`.

Not affiliated with GitHub or any game studio.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    log.info(
        "api_starting",
        version=VERSION,
        environment=settings.environment,
        github_token=bool(settings.github_token),
        oauth=settings.oauth_configured,
    )
    yield
    await close_github_client()
    await close_redis()
    await dispose_engine()
    log.info("api_stopped")


app = FastAPI(
    title="Sigil API",
    version=VERSION,
    description=DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={"name": "Sigil", "url": settings.public_web_url},
    license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
    openapi_tags=[
        {"name": "cards", "description": "Scout a profile and read its card."},
        {"name": "versus", "description": "Head-to-head races across six sectors."},
        {"name": "garage", "description": "A signed-in user's saved cards and rivals."},
        {"name": "league", "description": "Weekly championship and leaderboards."},
        {"name": "awards", "description": "Unlockable awards and progress."},
        {"name": "meta", "description": "Themes, methodology and site statistics."},
        {"name": "auth", "description": "GitHub OAuth and account deletion."},
        {"name": "api-keys", "description": "Keys for the public API."},
        {"name": "embeds", "description": "Badges for READMEs."},
        {"name": "health", "description": "Probes."},
    ],
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
    max_age=600,
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Bind request context to the logger and attach rate-limit headers."""
    structlog.contextvars.clear_contextvars()
    ip = client_ip(request)
    request.state.client_ip = ip
    structlog.contextvars.bind_contextvars(path=request.url.path, method=request.method, ip=ip)

    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)

    for header, value in getattr(request.state, "rate_limit_headers", {}).items():
        response.headers[header] = value
    response.headers["X-Response-Time-Ms"] = str(duration_ms)

    if request.url.path not in ("/health", "/health/live"):
        log.info("request", status=response.status_code, duration_ms=duration_ms)
    return response


@app.exception_handler(SigilError)
async def sigil_error_handler(request: Request, exc: SigilError) -> JSONResponse:
    """Domain errors become a friendly envelope the frontend shows verbatim."""
    headers: dict[str, str] = {}
    retry_after = exc.context.get("retry_after")
    if retry_after:
        headers["Retry-After"] = str(retry_after)
    log.info("handled_error", code=exc.code, status=exc.status_code, message=exc.message)
    return JSONResponse(exc.to_dict(), status_code=exc.status_code, headers=headers)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last resort. Logs with a stack trace, returns nothing internal."""
    log.error("unhandled_error", error=str(exc), error_type=type(exc).__name__, exc_info=exc)
    _report_to_error_tracker(exc, request)
    return JSONResponse(
        {
            "error": {
                "code": "internal_error",
                "message": "Something went wrong on our side. Try again in a moment.",
            }
        },
        status_code=500,
    )


def _report_to_error_tracker(exc: Exception, request: Request) -> None:
    """Hook for Sentry or equivalent. No-op unless SENTRY_DSN is configured."""
    if not settings.sentry_dsn:
        return
    try:  # pragma: no cover - optional dependency
        import sentry_sdk

        sentry_sdk.capture_exception(exc)
    except Exception:
        log.warning("error_tracker_unavailable")


app.include_router(health_router)
app.include_router(api_router, prefix=settings.api_v1_prefix)

# Badge lives outside /api/v1 so README markdown stays short.
from app.api.embeds import router as embeds_router  # noqa: E402

app.include_router(embeds_router)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, Any]:
    return {
        "name": "Sigil API",
        "version": VERSION,
        "docs": "/docs",
        "methodology": f"{settings.api_v1_prefix}/methodology",
        "web": settings.public_web_url,
        "disclaimer": "Not affiliated with GitHub or any game studio.",
    }
