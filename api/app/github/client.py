"""GitHub API client.

Design notes
------------
* **GraphQL first.** One round trip fetches the whole profile. REST is used
  only for public event timestamps, which GraphQL does not expose with an
  hour component.
* **Conditional requests.** REST calls send ``If-None-Match`` with the stored
  ETag; a 304 costs no rate-limit quota and we serve the cached body. GraphQL
  is a POST and cannot carry an ETag, so responses are cached in Redis under a
  hash of (query, variables) instead.
* **Backoff.** Transient failures and secondary rate limits are retried with
  exponential backoff; a primary rate-limit exhaustion is *not* retried, it
  raises so the caller can serve stale data instead.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import random
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.cache import cache_get_json, cache_set_json
from app.core.config import settings
from app.core.errors import (
    BotAccount,
    GitHubRateLimited,
    GitHubUnavailable,
    ProfileIsOrganization,
    ProfileNotFound,
)
from app.core.logging import get_logger
from app.github import queries

log = get_logger("sigil.github")

_USER_AGENT = "sigil-card-rater/0.1 (+https://github.com)"
_MAX_ATTEMPTS = 4


def _cache_key(prefix: str, payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str).encode()
    return f"gh:{prefix}:{hashlib.sha256(blob).hexdigest()[:32]}"


class RateLimitState:
    """Last-seen rate-limit numbers, surfaced on /health and in logs."""

    def __init__(self) -> None:
        self.limit: int | None = None
        self.remaining: int | None = None
        self.reset_at: datetime | None = None

    def update(self, limit: Any, remaining: Any, reset_at: Any) -> None:
        try:
            if limit is not None:
                self.limit = int(limit)
            if remaining is not None:
                self.remaining = int(remaining)
            if reset_at:
                if isinstance(reset_at, str):
                    self.reset_at = datetime.fromisoformat(reset_at.replace("Z", "+00:00"))
                elif isinstance(reset_at, int | float):
                    self.reset_at = datetime.fromtimestamp(float(reset_at), tz=UTC)
        except (TypeError, ValueError):
            pass

    def as_dict(self) -> dict[str, Any]:
        return {
            "limit": self.limit,
            "remaining": self.remaining,
            "reset_at": self.reset_at.isoformat() if self.reset_at else None,
        }


rate_limit_state = RateLimitState()


class GitHubClient:
    """Async GitHub client. One instance per process; safe to share."""

    def __init__(self, token: str | None = None, *, client: httpx.AsyncClient | None = None):
        self._token = token if token is not None else settings.github_token
        self._client = client
        self._owns_client = client is None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(settings.github_request_timeout),
                headers={"User-Agent": _USER_AGENT, "Accept": "application/vnd.github+json"},
                follow_redirects=True,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    # -- GraphQL ------------------------------------------------------------

    async def graphql(
        self,
        query: str,
        variables: dict[str, Any],
        *,
        cache_ttl: int | None = None,
        tolerate_errors: bool = False,
    ) -> dict[str, Any]:
        """Run a GraphQL query, with a Redis read-through cache.

        ``tolerate_errors`` returns partial ``data`` when GitHub reports field
        errors, which is what the best-effort extras query wants.
        """
        ttl = settings.github_cache_ttl_seconds if cache_ttl is None else cache_ttl
        key = _cache_key("gql", {"q": query, "v": variables})

        if ttl > 0:
            cached = await cache_get_json(key)
            if cached is not None:
                log.debug("github_graphql_cache_hit", key=key)
                return cached

        payload = {"query": query, "variables": variables}
        last_error: Exception | None = None

        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                client = await self._http()
                resp = await client.post(
                    settings.github_graphql_url,
                    json=payload,
                    headers=self._auth_headers(),
                )
            except httpx.HTTPError as exc:
                last_error = exc
                await self._sleep_backoff(attempt, reason="transport")
                continue

            if resp.status_code in (502, 503, 504):
                last_error = GitHubUnavailable()
                await self._sleep_backoff(attempt, reason=f"http_{resp.status_code}")
                continue

            if resp.status_code == 401:
                raise GitHubUnavailable(
                    "Our GitHub credentials were rejected. An operator has been notified."
                )

            if resp.status_code in (403, 429):
                retry_after = resp.headers.get("retry-after")
                if retry_after:  # secondary rate limit: back off and retry
                    await asyncio.sleep(min(float(retry_after), 30.0))
                    continue
                if resp.headers.get("x-ratelimit-remaining") == "0":
                    rate_limit_state.update(
                        resp.headers.get("x-ratelimit-limit"),
                        0,
                        resp.headers.get("x-ratelimit-reset"),
                    )
                    raise GitHubRateLimited()
                last_error = GitHubUnavailable()
                await self._sleep_backoff(attempt, reason="forbidden")
                continue

            if resp.status_code >= 400:
                raise GitHubUnavailable(f"GitHub returned {resp.status_code}.")

            # A 200 carrying an HTML error page or an empty body happens
            # during a GitHub blip. Treat it as the transient failure it is
            # and retry, rather than letting a JSON decode error escape.
            try:
                body = resp.json()
            except ValueError:
                last_error = GitHubUnavailable("GitHub returned a malformed response.")
                await self._sleep_backoff(attempt, reason="bad_json")
                continue
            if not isinstance(body, dict):
                last_error = GitHubUnavailable("GitHub returned an unexpected response.")
                await self._sleep_backoff(attempt, reason="bad_shape")
                continue

            errors = body.get("errors") or []
            data = body.get("data")

            if errors:
                self._raise_for_graphql_errors(errors, tolerate=tolerate_errors and bool(data))

            if data is None:
                raise GitHubUnavailable("GitHub returned an empty response.")

            rl = data.get("rateLimit") or {}
            if rl:
                rate_limit_state.update(rl.get("limit"), rl.get("remaining"), rl.get("resetAt"))

            if ttl > 0:
                await cache_set_json(key, data, ttl)
            return data

        log.warning("github_graphql_exhausted", error=str(last_error))
        raise GitHubUnavailable() from last_error

    @staticmethod
    def _raise_for_graphql_errors(errors: list[dict[str, Any]], *, tolerate: bool) -> None:
        types = {e.get("type") for e in errors}
        messages = " ".join(str(e.get("message", "")) for e in errors)

        if "NOT_FOUND" in types or "Could not resolve to a User" in messages:
            raise ProfileNotFound()
        if "RATE_LIMITED" in types:
            raise GitHubRateLimited()
        if tolerate:
            log.info("github_graphql_partial", messages=messages[:300])
            return
        raise GitHubUnavailable(f"GitHub rejected the query: {messages[:200]}")

    @staticmethod
    async def _sleep_backoff(attempt: int, *, reason: str) -> None:
        delay = min(2 ** (attempt - 1), 8) + random.uniform(0, 0.4)
        log.info("github_retry", attempt=attempt, reason=reason, delay=round(delay, 2))
        await asyncio.sleep(delay)

    # -- REST ---------------------------------------------------------------

    async def rest(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int | None = None,
    ) -> Any:
        """GET a REST endpoint using a stored ETag for a conditional request.

        A 304 response costs nothing against the rate limit, so frequently
        polled endpoints stay cheap.
        """
        ttl = settings.github_cache_ttl_seconds if cache_ttl is None else cache_ttl
        key = _cache_key("rest", {"p": path, "q": params})
        cached = await cache_get_json(key) if ttl > 0 else None

        headers = {**self._auth_headers()}
        if cached and cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]

        url = f"{settings.github_rest_url}{path}"
        try:
            client = await self._http()
            resp = await client.get(url, params=params, headers=headers)
        except httpx.HTTPError as exc:
            if cached:
                return cached.get("body")
            raise GitHubUnavailable() from exc

        rate_limit_state.update(
            resp.headers.get("x-ratelimit-limit"),
            resp.headers.get("x-ratelimit-remaining"),
            resp.headers.get("x-ratelimit-reset"),
        )

        if resp.status_code == 304 and cached:
            log.debug("github_rest_not_modified", path=path)
            if ttl > 0:  # refresh the TTL, the body is still good
                await cache_set_json(key, cached, ttl)
            return cached.get("body")

        if resp.status_code == 404:
            return None
        if resp.status_code in (403, 429) and resp.headers.get("x-ratelimit-remaining") == "0":
            if cached:
                return cached.get("body")
            raise GitHubRateLimited()
        if resp.status_code >= 400:
            if cached:
                return cached.get("body")
            raise GitHubUnavailable(f"GitHub returned {resp.status_code} for {path}.")

        try:
            body = resp.json()
        except ValueError:
            if cached:
                return cached.get("body")
            raise GitHubUnavailable(f"GitHub returned a malformed response for {path}.") from None
        if ttl > 0:
            await cache_set_json(key, {"etag": resp.headers.get("etag"), "body": body}, ttl)
        return body

    # -- High level ---------------------------------------------------------

    async def fetch_profile_bundle(
        self, login: str, *, window_days: int = 365, now: datetime | None = None
    ) -> dict[str, Any]:
        """Fetch everything the scoring engine needs for one profile.

        Returns a dict with ``core``, ``extras``, ``foreign_issues`` and
        ``events`` keys. Only ``core`` is guaranteed.
        """
        now = now or datetime.now(UTC)
        start = now.timestamp() - window_days * 86_400
        variables = {
            "login": login,
            "from": datetime.fromtimestamp(start, tz=UTC).isoformat().replace("+00:00", "Z"),
            "to": now.isoformat().replace("+00:00", "Z"),
        }

        core = await self.graphql(queries.CORE_PROFILE_QUERY, variables)
        user = core.get("user")
        if not user:
            # repositoryOwner tells an organization apart from a typo.
            kind = await self._account_type(login)
            if kind == "Organization":
                raise ProfileIsOrganization()
            raise ProfileNotFound()

        if user.get("__typename") == "Organization":
            raise ProfileIsOrganization()
        if _looks_like_bot(user):
            raise BotAccount()

        extras, foreign_issues, events, orgs, yearly = await asyncio.gather(
            self._fetch_extras(login),
            self._fetch_foreign_issue_count(login),
            self._fetch_public_events(login),
            self._fetch_public_orgs(login),
            self._fetch_yearly_contributions(login, user.get("createdAt"), now),
            return_exceptions=True,
        )

        # Spliced in under the shape the GraphQL field used to return, so the
        # normaliser does not care where it came from.
        user["organizations"] = {"nodes": orgs if isinstance(orgs, list) else []}

        return {
            "core": user,
            "yearly": yearly if isinstance(yearly, list) else [],
            "extras": extras if isinstance(extras, dict) else {},
            "foreign_issues": foreign_issues if isinstance(foreign_issues, int) else 0,
            "events": events if isinstance(events, list) else [],
            "fetched_at": now.isoformat(),
            "window_days": window_days,
        }

    async def _account_type(self, login: str) -> str | None:
        try:
            data = await self.graphql(
                queries.ACCOUNT_TYPE_QUERY, {"login": login}, tolerate_errors=True
            )
        except (ProfileNotFound, GitHubUnavailable):
            return None
        owner = data.get("repositoryOwner") or {}
        return owner.get("__typename")

    async def _fetch_extras(self, login: str) -> dict[str, Any]:
        try:
            data = await self.graphql(queries.EXTRAS_QUERY, {"login": login}, tolerate_errors=True)
            return data.get("user") or {}
        except Exception as exc:
            log.info("github_extras_failed", login=login, error=str(exc))
            return {}

    async def _fetch_public_orgs(self, login: str) -> list[dict[str, Any]]:
        """Public organization memberships.

        GraphQL's ``organizations`` connection needs the ``read:org`` scope
        even to read public memberships, which would make an unscoped token
        useless for scouting. REST returns the public ones with no scope at
        all, and public membership is what the rating should count anyway.
        """
        try:
            data = await self.rest(f"/users/{login}/orgs", params={"per_page": 5})
            if not isinstance(data, list):
                return []
            return [
                {"login": item.get("login"), "name": item.get("description")}
                for item in data[:5]
                if isinstance(item, dict)
            ]
        except Exception as exc:
            log.info("github_orgs_failed", login=login, error=str(exc))
            return []

    async def _fetch_yearly_contributions(
        self, login: str, created_at: str | None, now: datetime
    ) -> list[dict[str, Any]]:
        """Contribution totals per calendar year, newest last.

        ``contributionsCollection`` only spans a year at a time, so one aliased
        block per year goes out in a single request. Years before the account
        existed are not asked for.
        """
        start_year = now.year - 4
        if created_at:
            with contextlib.suppress(ValueError):
                start_year = max(start_year, int(created_at[:4]))
        years = list(range(start_year, now.year + 1))
        if not years:
            return []

        blocks = []
        for year in years:
            end = (
                f"{year}-12-31T23:59:59Z" if year < now.year else now.strftime("%Y-%m-%dT%H:%M:%SZ")
            )
            blocks.append(
                f"y{year}: contributionsCollection("
                f'from: "{year}-01-01T00:00:00Z", to: "{end}") {{ '
                "contributionCalendar { totalContributions } "
                "totalCommitContributions totalPullRequestContributions "
                "totalPullRequestReviewContributions totalIssueContributions "
                "restrictedContributionsCount }"
            )
        query = "query($login: String!) { user(login: $login) { " + " ".join(blocks) + " } }"

        try:
            data = await self.graphql(query, {"login": login}, tolerate_errors=True)
        except Exception as exc:
            log.info("github_yearly_failed", login=login, error=str(exc))
            return []

        user = data.get("user") or {}
        out: list[dict[str, Any]] = []
        for year in years:
            block = user.get(f"y{year}") or {}
            calendar = block.get("contributionCalendar") or {}
            out.append(
                {
                    "year": year,
                    "total": int(calendar.get("totalContributions") or 0),
                    "commits": int(block.get("totalCommitContributions") or 0),
                    "pull_requests": int(block.get("totalPullRequestContributions") or 0),
                    "reviews": int(block.get("totalPullRequestReviewContributions") or 0),
                    "issues": int(block.get("totalIssueContributions") or 0),
                    "private": int(block.get("restrictedContributionsCount") or 0),
                }
            )
        return out

    async def _fetch_foreign_issue_count(self, login: str) -> int:
        """Issues opened by *other* people on repositories this user owns."""
        try:
            data = await self.graphql(
                queries.FOREIGN_ISSUES_QUERY,
                {"q": f"user:{login} is:issue -author:{login}"},
                tolerate_errors=True,
            )
            return int((data.get("search") or {}).get("issueCount") or 0)
        except Exception as exc:
            log.info("github_foreign_issues_failed", login=login, error=str(exc))
            return 0

    async def _fetch_public_events(self, login: str) -> list[dict[str, Any]]:
        """Public events carry an hour-of-day, which GraphQL does not expose.

        This is the one place REST is genuinely required; it feeds the
        late-night commit ratio behind the "Night Coder" archetype.
        """
        try:
            body = await self.rest(f"/users/{login}/events/public", params={"per_page": 100})
            return body if isinstance(body, list) else []
        except Exception as exc:
            log.info("github_events_failed", login=login, error=str(exc))
            return []


def _looks_like_bot(user: dict[str, Any]) -> bool:
    """Heuristic bot detection.

    GraphQL returns ``Bot`` as a typename only for App accounts; plenty of
    automation runs on ordinary user accounts, so we also look at the login
    and the bio.
    """
    if user.get("__typename") == "Bot":
        return True
    login = (user.get("login") or "").lower()
    if login.endswith(("[bot]", "-bot", "_bot")) or login in {"dependabot", "renovate"}:
        return True
    bio = (user.get("bio") or "").lower()
    return bio.startswith("bot ") or "i am a bot" in bio or "automated account" in bio


_default_client: GitHubClient | None = None


def get_github_client() -> GitHubClient:
    global _default_client
    if _default_client is None:
        _default_client = GitHubClient()
    return _default_client


async def close_github_client() -> None:
    global _default_client
    if _default_client is not None:
        await _default_client.aclose()
    _default_client = None
