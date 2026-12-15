# Build context is the repository root so the worker image can reuse this layout.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl build-essential libpq-dev \
 && rm -rf /var/lib/apt/lists/*

# Dependency layer: changes rarely, cached across code edits.
COPY api/pyproject.toml /srv/api/pyproject.toml
RUN pip install --upgrade pip setuptools wheel \
 && pip install "fastapi>=0.115.0" "uvicorn[standard]>=0.32.0" "pydantic>=2.9.0" \
      "pydantic-settings>=2.6.0" "sqlalchemy[asyncio]>=2.0.36" asyncpg "psycopg[binary]>=3.2.0" \
      "alembic>=1.14.0" "redis>=5.2.0" "arq>=0.26.0" "httpx>=0.27.2" python-multipart \
      itsdangerous structlog orjson tenacity

WORKDIR /srv/api
COPY api/ /srv/api/
# Seeding and the dev runner are part of the image: `docker compose exec api
# python /srv/scripts/seed.py --demo` is the documented way to get data in.
COPY scripts/ /srv/scripts/

RUN addgroup --system sigil && adduser --system --ingroup sigil sigil \
 && chown -R sigil:sigil /srv
USER sigil

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
