"""Themes, methodology and site statistics."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, RateLimited
from app.core.config import settings
from app.schemas.card import ThemeOut
from app.scoring.base import SCORE_MAX, SCORE_MIN
from app.scoring.registry import ENGINE_VERSION, STAT_MODULES
from app.scoring.tiers import TIERS
from app.services import scout, versus
from app.services.themes import list_themes

router = APIRouter(tags=["meta"])


@router.get(
    "/themes",
    response_model=list[ThemeOut],
    summary="Available liveries",
    description=(
        "Every theme with its unlock rule. Pass `rating` and `versus_wins` to "
        "get the unlock state and progress for a particular profile."
    ),
)
async def get_themes(
    _: RateLimited,
    rating: Annotated[int, Query(ge=0, le=99)] = 0,
    versus_wins: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return list_themes(rating=rating, versus_wins=versus_wins)


@router.get(
    "/methodology",
    summary="The complete scoring formula",
    description=(
        "Everything behind a rating: the six stats, every sub-metric and its "
        "weight, the normalisation method, the tier bands and the anti-gaming "
        "rules. This endpoint is the source of truth for the /methodology page."
    ),
)
async def get_methodology(_: RateLimited) -> dict:
    return {
        "engine_version": ENGINE_VERSION,
        "scale": {"min": SCORE_MIN, "max": SCORE_MAX},
        "overall": {
            "formula": "Weighted mean of the six stats, rounded to the nearest whole number.",
            "weights": settings.normalised_stat_weights,
            "configurable": True,
            "note": (
                "Weights are configuration, not code: an operator can retune the "
                "balance without a deployment."
            ),
        },
        "normalisation": {
            "method": "percentile rank against the scored population",
            "log_scaling": (
                "Stars, forks, followers and other power-law metrics are "
                "compressed with log1p before ranking, so each tenfold increase "
                "is worth a similar step."
            ),
            "bootstrap": (
                f"Until {settings.score_min_population} profiles have been scored, "
                "a bundled reference distribution is used so the first cards are "
                "still sensibly calibrated."
            ),
            "curve": (
                "A mild S-curve separates the crowded middle of the distribution; "
                "a perfect percentile still returns 99."
            ),
        },
        "stats": [stat.as_dict() for stat in STAT_MODULES],
        "tiers": [
            {
                "stars": t.stars,
                "name": t.name,
                "min_rating": t.min_rating,
                "max_rating": t.max_rating,
                "blurb": t.blurb,
            }
            for t in TIERS
        ],
        "anti_gaming": [
            {
                "rule": "Per-day contribution cap",
                "detail": (
                    "No single day contributes more than 20 contributions to the "
                    "volume metrics, so one scripted afternoon cannot inflate Drive."
                ),
            },
            {
                "rule": "Burst detection",
                "detail": (
                    "If more than 60% of a year's contributions fall in the busiest "
                    "four weeks and fewer than 20 weeks are active, Drive is reduced "
                    "by 15%."
                ),
            },
            {
                "rule": "Empty repositories ignored",
                "detail": (
                    "Repositories under 12 KB with no stars do not count toward "
                    "scale; a profile padded with empty repositories loses 12% of Heist."
                ),
            },
            {
                "rule": "Forks excluded",
                "detail": "Forks you have not changed are never counted as your work.",
            },
            {
                "rule": "Unmerged pull request walls",
                "detail": (
                    "Opening many pull requests that nobody merges reduces Gunplay "
                    "by 20%; a median merged change of one or two lines costs a "
                    "further 10%."
                ),
            },
            {
                "rule": "Single-repository review farming",
                "detail": ("100+ reviews confined to one repository reduces Stealth by 15%."),
            },
            {
                "rule": "Follow-back inflation",
                "detail": (
                    "A large following with few followers and almost no published "
                    "work reduces Reputation by 20%."
                ),
            },
            {
                "rule": "Bot accounts",
                "detail": "Accounts identified as bots are not rated at all.",
            },
            {
                "rule": "New accounts",
                "detail": (
                    "Community signals on accounts under six months old are "
                    "discounted by 10% until there is more history."
                ),
            },
        ],
        "data_sources": [
            {
                "source": "GitHub GraphQL API",
                "used_for": (
                    "Profile, contribution calendar, repositories, pull requests, "
                    "reviews, issues, discussions and sponsors."
                ),
            },
            {
                "source": "GitHub REST API (public events)",
                "used_for": (
                    "Hour-of-day activity, which GraphQL does not expose. This "
                    "drives the Night Coder and Weekend Driver archetypes only."
                ),
            },
        ],
        "limits": [
            "Only public activity is counted unless you explicitly opt in.",
            "Private contribution counts, when opted in, are aggregate only — "
            "repository names and contents are never read or stored.",
            "GitHub's contribution calendar covers 12 months, so Drive is a "
            "12-month measure by construction.",
            "Merge rate is measured on the 100 most recent pull requests and "
            "projected over the full history.",
            "Country is inferred from a free-text location field and is often "
            "absent; a profile with no recognised location simply does not "
            "appear on a country leaderboard.",
            "Organizations are not rated — Sigil scores individual accounts.",
        ],
        "faq": [
            {
                "question": "Why is my rating lower than I expected?",
                "answer": (
                    "Every stat is a rank against everybody else, not an absolute "
                    "score. A rating of 50 means an average scored profile, which "
                    "is a perfectly good place to be. The DATA tab shows exactly "
                    "which sub-metric held each stat back."
                ),
            },
            {
                "question": "Why does my private work not count?",
                "answer": (
                    "By default Sigil asks GitHub for read:user only, which cannot "
                    "see private contributions. You can opt in to counting the "
                    "aggregate number from your settings."
                ),
            },
            {
                "question": "Can I raise my rating by committing more?",
                "answer": (
                    "Up to a point. Drive caps each day at 20 contributions and "
                    "rewards an even spread across the year, so steady work beats "
                    "a burst. The other five stats do not move at all with commit "
                    "count."
                ),
            },
            {
                "question": "How often is a card updated?",
                "answer": (
                    f"A card is recomputed on demand at most once every "
                    f"{settings.scout_cache_ttl_seconds // 3600} hours, and once a "
                    "week automatically so the trend charts have a weekly series."
                ),
            },
            {
                "question": "How do I get my data removed?",
                "answer": (
                    "Sign in with GitHub and delete your card from your card page. "
                    "That removes the profile, every snapshot, award and card image "
                    "record, permanently."
                ),
            },
        ],
    }


@router.get("/stats", summary="Site statistics")
async def get_stats(session: DbSession, _: RateLimited) -> dict:
    from app.services.percentiles import population_summary

    summary = await population_summary(session)
    return {
        "cards_rated": await scout.cards_rated_count(session),
        "population": summary["count"],
        "mean_rating": summary["mean_rating"],
        "mean_stats": summary["mean_stats"],
        "sectors": versus.SECTOR_COUNT,
    }


@router.get("/samples", summary="Sample cards for the home page showcase")
async def get_samples(
    session: DbSession, _: RateLimited, limit: Annotated[int, Query(ge=1, le=24)] = 10
) -> dict:
    """Demo cards for the rotating showcase.

    The showcase is decoration on a public page, so it only ever shows the
    seeded ``demo-*`` profiles. Putting a real person's face and rating on the
    front page is not something they opted into by being scouted once.
    """
    from sqlalchemy import select

    from app.api.presenters import card_dict
    from app.models import GitHubProfile, ScoreSnapshot

    rows = (
        await session.execute(
            select(GitHubProfile, ScoreSnapshot)
            .join(ScoreSnapshot, ScoreSnapshot.profile_id == GitHubProfile.id)
            .where(
                ScoreSnapshot.is_current.is_(True),
                GitHubProfile.deleted_at.is_(None),
                GitHubProfile.login.like("demo-%"),
            )
            .order_by(ScoreSnapshot.rating.desc())
            .limit(limit)
        )
    ).all()

    return {
        "samples": [card_dict(profile, snapshot, include_raw=False) for profile, snapshot in rows],
        "count": len(rows),
    }
