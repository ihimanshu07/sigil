"""Contracts shared by every scoring module.

A stat module is a small, pure object: given clean metrics and a population
distribution it returns a score out of 99, the sub-metrics that produced it,
and a sentence explaining itself. Nothing else in the engine knows what a
module does internally, so adding a seventh stat means adding one file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


def _percentile_display(percentile: float) -> str:
    """Render a 0..1 percentile as "top 12%" or "bottom 4%".

    Everything used to read as "top N%", which made the bottom of the field
    sound like praise: a profile with no activity at all scored "top 100%".
    Below the median the label flips, so a weak placing reads as one.
    """
    if percentile < 0.5:
        return f"bottom {max(1, round(percentile * 100))}%"
    return f"top {max(1, round((1 - percentile) * 100))}%"


# The score scale. 0 is the floor, 99 the ceiling — never 100, so the card
# always reads as a two-digit rating.
SCORE_MIN = 0
SCORE_MAX = 99


@dataclass(slots=True)
class SubMetric:
    """One measured input to a stat, with everything the DATA tab shows."""

    key: str
    label: str
    raw: float
    display: str
    percentile: float  # 0..1 against the scored population
    weight: float  # share of the parent stat
    description: str = ""
    unit: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "raw": self.raw,
            "display": self.display,
            "percentile": round(self.percentile, 4),
            "percentile_display": _percentile_display(self.percentile),
            "weight": round(self.weight, 4),
            "description": self.description,
            "unit": self.unit,
        }


@dataclass(slots=True)
class StatResult:
    """A module's output."""

    code: str
    score: int
    sub_metrics: list[SubMetric] = field(default_factory=list)
    explanation: str = ""
    penalty: float = 0.0  # points removed by anti-gaming rules
    penalty_reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "score": self.score,
            "sub_metrics": [s.as_dict() for s in self.sub_metrics],
            "explanation": self.explanation,
            "penalty": round(self.penalty, 2),
            "penalty_reasons": self.penalty_reasons,
            "notes": self.notes,
        }


@runtime_checkable
class StatModule(Protocol):
    """Interface every stat module satisfies."""

    code: str
    name: str
    tagline: str
    description: str
    measures: list[str]

    def compute(self, metrics: dict[str, Any], dist: Any) -> StatResult: ...
