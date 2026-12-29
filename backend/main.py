"""AGRI LINK SUDAN — FastAPI Modular Monolith Entrypoint (/api/v1/ + Offline-first PWA)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.core.config import settings
from backend.modules.agriculture.router import router as agriculture_router
from backend.modules.ai_pricing.router import router as ai_router
from backend.modules.analytics.router import router as analytics_router
from backend.modules.identity.router import router as identity_router
from backend.modules.logistics.router import router as logistics_router
from backend.modules.marketplace.router import router as marketplace_router
from backend.modules.matching.router import router as matching_router
from backend.modules.negotiation.router import router as negotiation_router
from backend.modules.notifications.router import router as notifications_router
from backend.modules.reputation.router import router as reputation_router
from backend.modules.sync.router import router as sync_router
from backend.modules.transactions.router import router as transactions_router
from backend.seed import seed_all

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_all()
    yield


app = FastAPI(
    title="AGRI LINK SUDAN API",
    description=(
        "منصة الوساطة الزراعية الرقمية الذكية للسودان — REST API v1 "
        "بنيت وفق خط الأساس المعتمد (القرارات 1–65) بنمط Modular Monolith."
    ),
    version=settings.version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message_ar": "حدث خطأ غير متوقع في الخادم.",
            "detail": str(exc) if settings.environment == "development" else "Contact support.",
        },
    )


# Health check (Decision 59)
@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.version,
        "environment": settings.environment,
        "architecture": "Modular Monolith",
        "commission_policy": {
            "total_pct": (settings.seller_commission_rate + settings.buyer_commission_rate) * 100,
            "seller_pct": settings.seller_commission_rate * 100,
            "buyer_pct": settings.buyer_commission_rate * 100,
        },
        "offline_sync": "enabled",
    }


# Register all modular routers under /api/v1
for r in (
    identity_router,
    agriculture_router,
    marketplace_router,
    matching_router,
    ai_router,
    negotiation_router,
    transactions_router,
    logistics_router,
    reputation_router,
    sync_router,
    notifications_router,
    analytics_router,
):
    app.include_router(r, prefix=settings.api_prefix)


# Mount static frontend PWA files
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/sw.js", include_in_schema=False)
    def service_worker():
        return FileResponse(str(FRONTEND_DIR / "sw.js"), media_type="application/javascript")

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest():
        return FileResponse(str(FRONTEND_DIR / "manifest.webmanifest"), media_type="application/manifest+json")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
