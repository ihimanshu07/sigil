"""Response models. These drive the OpenAPI document at /docs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SubMetricOut(BaseModel):
    key: str
    label: str
    raw: float
    display: str
    percentile: float
    percentile_display: str
    weight: float
    description: str
    unit: str = ""


class StatDetailOut(BaseModel):
    code: str
    score: int
    sub_metrics: list[SubMetricOut] = Field(default_factory=list)
    explanation: str
    penalty: float = 0
    penalty_reasons: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ProfileOut(BaseModel):
    login: str
    name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    company: str | None = None
    location: str | None = None
    country: str | None = None
    country_name: str | None = None
    organization: str | None = None
    top_language: str | None = None
    followers: int = 0
    following: int = 0
    public_repos: int = 0
    player_number: int = 1
    github_created_at: datetime | None = None
    github_url: str


class CardOut(BaseModel):
    """A scored card: everything the CARD and DATA tabs render."""

    profile: ProfileOut
    rating: int = Field(ge=0, le=99)
    tier: str
    tier_stars: int = Field(ge=1, le=5)
    tier_blurb: str = ""
    archetype: str
    archetype_slug: str
    archetype_blurb: str = ""
    stats: dict[str, int]
    stat_details: dict[str, StatDetailOut]
    percentiles: dict[str, float | None] = Field(default_factory=dict)
    population_percentiles: dict[str, Any] = Field(default_factory=dict)
    penalties: dict[str, Any] = Field(default_factory=dict)
    languages: dict[str, Any] = Field(default_factory=dict)
    weights: dict[str, float] = Field(default_factory=dict)
    raw_metrics: dict[str, Any] = Field(default_factory=dict)
    record: dict[str, int] = Field(default_factory=dict)
    rank: dict[str, int] = Field(default_factory=dict)
    engine_version: str
    computed_at: datetime
    from_cache: bool = False
    refreshing: bool = False
    card_image_url: str
    badge_url: str
    share_url: str


class TrendPointOut(BaseModel):
    computed_at: datetime
    iso_year: int
    iso_week: int
    rating: int
    stats: dict[str, int]


class HistoryOut(BaseModel):
    login: str
    weeks: int
    points: list[TrendPointOut]
    rating_change: int = 0
    stat_changes: dict[str, int] = Field(default_factory=dict)


class ScoutStatusOut(BaseModel):
    status: str = Field(description="ok | queued | stale")
    login: str
    message: str
    card: CardOut | None = None


class AwardOut(BaseModel):
    slug: str
    name: str
    description: str
    hint: str
    icon: str
    tier: str
    category: str
    target: float
    progress: float
    progress_ratio: float
    unlocked: bool
    unlocked_at: datetime | None = None


class AwardsOut(BaseModel):
    login: str
    unlocked_count: int
    total_count: int
    awards: list[AwardOut]


class SectorOut(BaseModel):
    sector: int
    stat: str
    name: str
    tagline: str
    a: int
    b: int
    winner: str
    delta: int


class VersusOut(BaseModel):
    a: CardOut
    b: CardOut
    sectors: list[SectorOut]
    sectors_a: int
    sectors_b: int
    sectors_drawn: int
    winner: str | None
    decided_by: str
    clean_sweep: bool
    margin: int
    match_id: str | None = None
    room_code: str | None = None
    share_url: str
    result_image_url: str


class GarageItemOut(BaseModel):
    id: str
    login: str
    kind: str
    theme: str
    note: str | None = None
    rating_at_save: int | None = None
    rating_now: int | None = None
    rating_change: int | None = None
    tier: str | None = None
    avatar_url: str | None = None
    saved_at: datetime
    card_image_url: str


class GarageOut(BaseModel):
    cards: list[GarageItemOut]
    rivals: list[GarageItemOut]


class LeagueEntryOut(BaseModel):
    position: int
    login: str
    avatar_url: str | None = None
    points: float
    rating_points: float
    versus_points: float
    rating_start: int | None = None
    rating_now: int | None = None
    rating_delta: int
    versus_wins: int
    versus_losses: int
    country: str | None = None
    country_name: str | None = None
    organization: str | None = None
    language: str | None = None


class LeagueGroupOut(BaseModel):
    value: str
    members: int
    top_points: float


class SeasonOut(BaseModel):
    slug: str
    label: str
    iso_year: int
    iso_week: int
    starts_on: str
    ends_on: str
    is_active: bool
    closed_at: str | None = None


class LeagueOut(BaseModel):
    season: SeasonOut
    scope: str
    value: str | None = None
    entries: list[LeagueEntryOut]
    groups: list[LeagueGroupOut]
    total: int
    scoring: dict[str, Any] = Field(default_factory=dict)


class ThemeOut(BaseModel):
    slug: str
    name: str
    description: str
    order: int
    unlock: dict[str, Any]
    unlocked: bool
    progress: float | None = None
    palette: dict[str, Any]
    gradients: dict[str, Any] = Field(default_factory=dict)
    fonts: dict[str, Any]
    labels: dict[str, Any]
    texture: dict[str, Any] = Field(default_factory=dict)
    portrait: dict[str, Any] = Field(default_factory=dict)
    card: dict[str, Any] = Field(default_factory=dict)


class HealthOut(BaseModel):
    status: str
    version: str
    environment: str
    database: str
    redis: str
    github_rate_limit: dict[str, Any] = Field(default_factory=dict)
    cards_rated: int = 0


class ErrorBody(BaseModel):
    code: str
    message: str
    context: dict[str, Any] = Field(default_factory=dict)


class ErrorOut(BaseModel):
    error: ErrorBody
