"""Aggregate API v1 routers."""
from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    auth,
    chat,
    customers,
    deals,
    documents,
    extraction,
    intelligence,
    interactions,
    learning,
    memory,
    system,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(customers.router)
api_v1_router.include_router(deals.router)
api_v1_router.include_router(interactions.router)
api_v1_router.include_router(documents.router)
api_v1_router.include_router(extraction.router)
api_v1_router.include_router(memory.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(learning.router)
api_v1_router.include_router(intelligence.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(system.router)
