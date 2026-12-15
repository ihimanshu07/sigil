#!/usr/bin/env python
"""Run the API against the Compose database from the host, on Windows included.

Two local-only wrinkles this handles:

* psycopg's async mode cannot run on Windows' default ProactorEventLoop, so the
  selector loop is selected first. In Docker the app uses asyncpg on Linux and
  neither applies.
* Host port numbers come from the project's .env, so this script follows
  whatever DB_HOST_PORT / REDIS_HOST_PORT / API_HOST_PORT are set to.

Usage:  python scripts/dev_api.py [--port 8000]
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_DIR = ROOT / "api"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


def main() -> int:
    env = load_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(env.get("API_HOST_PORT", "8000")))
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    user = env.get("POSTGRES_USER", "sigil")
    password = env.get("POSTGRES_PASSWORD", "sigil")
    database = env.get("POSTGRES_DB", "sigil")
    db_port = env.get("DB_HOST_PORT", "5432")

    # psycopg rather than asyncpg: asyncpg's compiled extension is not always
    # loadable on a locked-down Windows host, and for local development the
    # performance difference is irrelevant.
    os.environ.setdefault(
        "DATABASE_URL",
        f"postgresql+psycopg://{user}:{password}@localhost:{db_port}/{database}",
    )
    os.environ.setdefault("REDIS_HOST", "localhost")
    os.environ.setdefault("REDIS_PORT", env.get("REDIS_HOST_PORT", "6379"))
    for key in ("PUBLIC_API_URL", "PUBLIC_WEB_URL", "CORS_ORIGINS", "GITHUB_TOKEN"):
        if key in env:
            os.environ.setdefault(key, env[key])

    sys.path.insert(0, str(API_DIR))
    os.chdir(API_DIR)

    import uvicorn

    config = uvicorn.Config(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        loop="none",
    )
    server = uvicorn.Server(config)

    # uvicorn selects ProactorEventLoop on Windows, which psycopg's async mode
    # refuses. Drive the server on a selector loop instead; on Linux this is
    # already the default and the branch is a no-op.
    loop_factory = (
        asyncio.SelectorEventLoop if sys.platform == "win32" else asyncio.new_event_loop
    )
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(server.serve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
