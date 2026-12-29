"""AGRI LINK SUDAN — Central configuration (aligned with Decisions 1–65)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class MatchingWeights:
    """Initial experimental matching weights (Section 6 & Decision 13). Total = 1.00."""
    crop_and_specs: float = 0.35
    price: float = 0.25
    quantity: float = 0.20
    location: float = 0.10
    delivery_date: float = 0.10


@dataclass
class Settings:
    app_name: str = "AGRI LINK SUDAN"
    app_name_ar: str = "منصة أغري لينك السودان"
    api_prefix: str = "/api/v1"
    version: str = "1.0.0"
    environment: str = os.getenv("ALS_ENV", "development")

    # PostgreSQL + PostGIS in production/staging; SQLite fallback for instant local dev/demo.
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DATA_DIR / 'agri_link_sudan.db'}",
    )
    use_pg_schemas: bool = os.getenv("ALS_USE_PG_SCHEMAS", "false").lower() == "true"

    # Auth & security (Decisions 25, 32, 33)
    secret_key: str = os.getenv("ALS_SECRET_KEY", "dev-change-me-in-production-agri-link-sudan-2026")
    token_ttl_seconds: int = int(os.getenv("ALS_TOKEN_TTL", str(60 * 60 * 24 * 7)))
    otp_ttl_seconds: int = 300

    # Commission policy (Decision 2 & Decision 44): 2% total (1% seller + 1% buyer)
    seller_commission_rate: float = float(os.getenv("ALS_SELLER_COMMISSION_RATE", "0.01"))
    buyer_commission_rate: float = float(os.getenv("ALS_BUYER_COMMISSION_RATE", "0.01"))

    # Matching weights (Section 6 & Decision 13)
    matching_weights: MatchingWeights = field(default_factory=MatchingWeights)

    # Privacy & compliance (Decisions 50–54)
    default_currency: str = "SDG"
    pilot_states: tuple[str, ...] = ("القضارف", "سنار", "النيل الأبيض")
    pilot_crops: tuple[str, ...] = ("السمسم", "الذرة الرفيعة", "الفول السوداني")

    # Data classification
    cors_origins: tuple[str, ...] = ("*",)


settings = Settings()
