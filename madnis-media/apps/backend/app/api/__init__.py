from fastapi import APIRouter

from app.api.routes import assets, auth, chat, export, pipeline, projects, shots

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])
api_router.include_router(chat.router, tags=["Chat"])
api_router.include_router(pipeline.router, tags=["Pipeline"])
api_router.include_router(assets.router, tags=["Assets"])
api_router.include_router(shots.router, tags=["Shots"])
api_router.include_router(export.router, tags=["Export"])
