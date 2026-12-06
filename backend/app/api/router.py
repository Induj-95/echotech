from fastapi import APIRouter

from app.api.routes import (
    analytics,
    auth,
    conflicts,
    decisions,
    demo,
    discoveries,
    documents,
    graph,
    health,
    memory,
    notifications,
    search,
    settings,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(search.router)
api_router.include_router(memory.router)
api_router.include_router(graph.router)
api_router.include_router(discoveries.router)
api_router.include_router(conflicts.router)
api_router.include_router(decisions.router)
api_router.include_router(analytics.router)
api_router.include_router(settings.router)
api_router.include_router(notifications.router)
api_router.include_router(demo.router)
