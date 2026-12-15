"""Domain exceptions mapped to friendly HTTP responses.

Each carries a machine code plus a human sentence the frontend can show as-is,
which is how the "friendly empty states" requirement is met end to end.
"""

from __future__ import annotations

from typing import Any


class SigilError(Exception):
    status_code: int = 500
    code: str = "internal_error"
    message: str = "Something went wrong on our side. Try again in a moment."

    def __init__(self, message: str | None = None, **context: Any) -> None:
        self.message = message or self.message
        self.context = context
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"error": {"code": self.code, "message": self.message}}
        if self.context:
            payload["error"]["context"] = self.context
        return payload


class InvalidUsername(SigilError):
    status_code = 422
    code = "invalid_username"
    message = "That is not a valid GitHub username."


class ProfileNotFound(SigilError):
    status_code = 404
    code = "profile_not_found"
    message = "No GitHub account with that handle. Check the spelling?"


class ProfileIsOrganization(SigilError):
    status_code = 422
    code = "profile_is_organization"
    message = (
        "That handle belongs to an organization, not a person. Sigil rates individual accounts."
    )


class ProfileTooNew(SigilError):
    status_code = 422
    code = "profile_too_new"
    message = (
        "This account has no public activity yet. Push some code and come back and we will rate it."
    )


class BotAccount(SigilError):
    status_code = 422
    code = "bot_account"
    message = "That looks like a bot account. Sigil only rates humans."


class GitHubUnavailable(SigilError):
    status_code = 503
    code = "github_unavailable"
    message = "GitHub is not answering right now. We will retry — try again shortly."


class GitHubRateLimited(SigilError):
    status_code = 429
    code = "github_rate_limited"
    message = "We have hit GitHub's rate limit. Cached results are still available."


class RateLimited(SigilError):
    status_code = 429
    code = "rate_limited"
    message = "Slow down a moment — too many requests from this address."


class Unauthorized(SigilError):
    status_code = 401
    code = "unauthorized"
    message = "Sign in with GitHub to do that."


class Forbidden(SigilError):
    status_code = 403
    code = "forbidden"
    message = "You do not have access to that."


class NotFound(SigilError):
    status_code = 404
    code = "not_found"
    message = "Not found."


class Conflict(SigilError):
    status_code = 409
    code = "conflict"
    message = "That already exists."


class ScoutInProgress(SigilError):
    status_code = 202
    code = "scout_in_progress"
    message = "Scouting this profile now. Check back in a few seconds."
