"""AI Pricing, Visual Traits & Model Registry router (Decisions 11, 12, 24, 48, 49)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.models.entities import AIModelVersion, DatasetVersion
from backend.modules.ai_pricing.service import analyze_visual_traits_stub, compute_price_guidance
from backend.schemas.api_schemas import PriceGuidanceIn, VisualInspectionIn

router = APIRouter(prefix="/ai", tags=["Artificial Intelligence"])


@router.post("/price-guidance")
def price_guidance(payload: PriceGuidanceIn, db: Session = Depends(get_db)):
    return compute_price_guidance(
        db,
        crop_id=payload.crop_id,
        state_name=payload.state_name,
        grade=payload.grade,
        seller_price_per_ton=payload.seller_price_per_ton,
    )


@router.post("/visual-inspection")
def visual_inspection(payload: VisualInspectionIn):
    return analyze_visual_traits_stub(payload.crop_name, payload.image_filename, payload.notes)


@router.get("/models")
def list_models(db: Session = Depends(get_db)):
    models = db.query(AIModelVersion).all()
    datasets = db.query(DatasetVersion).all()
    return {
        "models": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "task_type": m.task_type,
                "version": m.version,
                "deployment_mode": m.deployment_mode,
                "metrics": json.loads(m.metrics_json or "{}"),
                "limitations_ar": m.limitations_ar,
                "is_active": m.is_active,
                "trained_at": m.trained_at.isoformat(),
            }
            for m in models
        ],
        "datasets": [
            {
                "id": d.id,
                "name": d.name,
                "version": d.version,
                "source_summary": d.source_summary,
                "record_count": d.record_count,
                "consent_verified": d.consent_verified,
            }
            for d in datasets
        ],
    }
