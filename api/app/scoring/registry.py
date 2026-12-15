"""Stat module registry.

The engine never imports a module directly: it iterates this list. Adding a
stat means writing one file and adding one line here — nothing else in the
codebase needs to know.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import ModuleType
from typing import Any

from app.core.config import settings
from app.scoring.base import StatResult
from app.scoring.modules import cha, drv, gun, hst, rpt, stl

ENGINE_VERSION = "1.0.0"


@dataclass(frozen=True, slots=True)
class RegisteredStat:
    code: str
    name: str
    tagline: str
    description: str
    measures: list[str]
    weights: dict[str, float]
    _module: ModuleType

    def compute(self, metrics: dict[str, Any], dist: Any) -> StatResult:
        return self._module.compute(metrics, dist)

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "tagline": self.tagline,
            "description": self.description,
            "measures": self.measures,
            "sub_metric_weights": self.weights,
            "stat_weight": settings.normalised_stat_weights.get(self.code, 0.0),
        }


def _register(module: ModuleType) -> RegisteredStat:
    return RegisteredStat(
        code=module.CODE,
        name=module.NAME,
        tagline=module.TAGLINE,
        description=module.DESCRIPTION,
        measures=list(module.MEASURES),
        weights=dict(module.WEIGHTS),
        _module=module,
    )


# Order matters: it is the order the card's 3x2 grid reads in.
STAT_MODULES: tuple[RegisteredStat, ...] = (
    _register(drv),
    _register(gun),
    _register(stl),
    _register(hst),
    _register(rpt),
    _register(cha),
)

STAT_CODES: tuple[str, ...] = tuple(s.code for s in STAT_MODULES)
STATS_BY_CODE: dict[str, RegisteredStat] = {s.code: s for s in STAT_MODULES}
