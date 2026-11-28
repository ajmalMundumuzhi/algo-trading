
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.proposals import router as proposals_router
from app.api.routes.analysis import router as analysis_router
from app.core.config import settings


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    auth_router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)

app.include_router(
    proposals_router,
    prefix="/api/v1/proposals",
    tags=["Trade Proposals"],
)

app.include_router(
    analysis_router,
    prefix="/api/v1/analysis",
    tags=["Agent Analysis"],
)


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "healthy",
        "application": settings.app_name,
    }
