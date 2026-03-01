from app.api.routes import (
    assets,
    auth,
    billing,
    chat,
    export,
    generation,
    pipeline,
    projects,
    shots,
)
from app.api.routes.ws import router as ws_router

api_routers = [
    auth.router,
    projects.router,
    chat.router,
    pipeline.router,
    assets.router,
    shots.router,
    export.router,
    billing.router,
    generation.router,
    ws_router,
]

__all__ = [
    "api_routers",
    "assets",
    "auth",
    "billing",
    "chat",
    "export",
    "generation",
    "pipeline",
    "projects",
    "shots",
    "ws_router",
]
