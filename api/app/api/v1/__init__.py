"""Version 1 of the public API."""

from fastapi import APIRouter

from app.api.v1 import auth, awards, garage, keys, league, meta, scout, versus

api_router = APIRouter()
api_router.include_router(scout.router)
api_router.include_router(versus.router)
api_router.include_router(garage.router)
api_router.include_router(league.router)
api_router.include_router(awards.router)
api_router.include_router(meta.router)
api_router.include_router(auth.router)
api_router.include_router(keys.router)

__all__ = ["api_router"]
