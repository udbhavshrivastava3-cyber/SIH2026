from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.api.v1 import api_router
from app.core.rate_limit import install_rate_limiter

REPORTS_DIR = Path(__file__).resolve().parent.parent / "generated_reports"


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI-Driven Hyper-Local Business Advisory for Rural Micro-Entrepreneurs (SIH26091)",
    )
    install_rate_limiter(app)
    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/api/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok", "app": settings.app_name}

    if REPORTS_DIR.exists():
        app.mount("/reports", StaticFiles(directory=str(REPORTS_DIR)), name="reports")

    return app


app = create_app()
