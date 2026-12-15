"""SQLAlchemy models. Importing this package registers every table on ``Base``."""

from app.models.apikey import ApiKey
from app.models.award import Award, UserAward
from app.models.base import Base
from app.models.card import Card
from app.models.garage import GarageItem
from app.models.league import LeaguePoint, LeagueSeason
from app.models.match import Match
from app.models.score import ScoreSnapshot, ScoutRequest
from app.models.user import GitHubProfile, User

__all__ = [
    "ApiKey",
    "Award",
    "Base",
    "Card",
    "GarageItem",
    "GitHubProfile",
    "LeaguePoint",
    "LeagueSeason",
    "Match",
    "ScoreSnapshot",
    "ScoutRequest",
    "User",
    "UserAward",
]
