"""Advisory AI Pricing & Visual Quality Service (Decisions 11, 12, 24, 48, 49).

Strictly enforces:
  - Pricing guidance is advisory only, cites source + observation date, never fabricates prices.
  - Visual quality analysis is restricted to visible traits only; explicitly refuses to claim
    moisture, aflatoxins, or laboratory-grade quality from photos alone.
"""
from __future__ import annotations

import statistics
from typing import Optional

from sqlalchemy.orm import Session

from backend.models.entities import Crop, PriceObservation


def compute_price_guidance(
    db: Session,
    *,
    crop_id: int,
    state_name: str,
    grade: Optional[str] = None,
    seller_price_per_ton: Optional[float] = None,
) -> dict:
    crop = db.get(Crop, crop_id)
    if not crop:
        return {"available": False, "message_ar": "المحصول غير موجود."}

    q = db.query(PriceObservation).filter(PriceObservation.crop_id == crop_id)
    state_obs = q.filter(PriceObservation.state_name == state_name).order_by(PriceObservation.observed_date.desc()).all()
    scope_note = f"ولاية {state_name}"

    obs = state_obs
    if not obs:
        obs = q.order_by(PriceObservation.observed_date.desc()).all()
        scope_note = "بيانات مرجعية وطنية (لعدم كفاية المشاهدات في الولاية المحددة)"

    if grade and obs:
        graded = [o for o in obs if o.grade and o.grade.upper() == grade.upper()]
        if len(graded) >= 2:
            obs = graded

    if not obs:
        return {
            "available": False,
            "crop_name_ar": crop.name_ar,
            "state_name": state_name,
            "advisory_only": True,
            "message_ar": "لا توجد بيانات تاريخية كافية لإصدار سعر إرشادي؛ لن يتم اختلاق أسعار.",
            "sources": [],
            "confidence_label": "غير متاح (بيانات غير كافية)",
        }

    prices = [o.price_per_ton_sdg for o in obs]
    avg_p = statistics.mean(prices)
    med_p = statistics.median(prices)
    low_p = min(prices)
    high_p = max(prices)
    latest_date = max(o.observed_date for o in obs)
    sources = sorted({f"{o.source_name} ({o.market_name})" for o in obs})

    confidence = "مرتفعة" if len(obs) >= 5 else ("متوسطة" if len(obs) >= 3 else "منخفضة (عينة محدودة)")

    seller_comparison = None
    if seller_price_per_ton is not None and med_p > 0:
        diff_pct = ((seller_price_per_ton - med_p) / med_p) * 100
        if diff_pct > 10:
            label = "أعلى من النطاق المرجعي"
        elif diff_pct < -10:
            label = "أقل من النطاق المرجعي"
        else:
            label = "ضمن النطاق المرجعي المعتاد"
        seller_comparison = {
            "seller_price_per_ton": seller_price_per_ton,
            "deviation_from_median_pct": round(diff_pct, 1),
            "assessment_ar": label,
        }

    return {
        "available": True,
        "advisory_only": True,
        "model_version": "price-estimator-stat-v1.0",
        "crop_id": crop.id,
        "crop_name_ar": crop.name_ar,
        "state_name": state_name,
        "grade": grade,
        "scope_note": scope_note,
        "sample_count": len(obs),
        "currency": "SDG",
        "unit": "ton",
        "suggested_min_sdg": round(low_p, 2),
        "suggested_median_sdg": round(med_p, 2),
        "suggested_mean_sdg": round(avg_p, 2),
        "suggested_max_sdg": round(high_p, 2),
        "latest_observation_date": latest_date,
        "sources": sources,
        "confidence_label": confidence,
        "seller_comparison": seller_comparison,
        "disclaimer_ar": (
            "هذا التقدير إرشادي فقط ومبني على مشاهدات تاريخية موثقة؛ لا يُعد ضماناً للسعر "
            "ولا يُغني عن التفاوض الفعلي بين الطرفين."
        ),
    }


def analyze_visual_traits_stub(crop_name: str, image_filename: str, notes: Optional[str] = None) -> dict:
    """
    Placeholder for PyTorch/OpenCV visible-defect classifier.
    Strictly adheres to Decision 12: NEVER claims moisture, toxins, or lab-grade proof from images.
    """
    return {
        "model_version": "cv-visible-traits-stub-v0.1",
        "status": "advisory_preliminary",
        "crop_name": crop_name,
        "image_filename": image_filename,
        "visible_assessment": {
            "color_uniformity": "غير مفحوص آلياً بعد (وضع تجريبي)",
            "visible_foreign_matter": "يتطلب تشغيل نموذج الرؤية الحاسوبية المدرّب على صور مرخصة",
            "visual_grade_hint": "يتطلب تحققاً بشرياً / معاينة فعلية",
        },
        "confidence": None,
        "limitations_ar": (
            "تنبيه إلزامي (القرار 12): تحليل الصور يقتصر على الصفات الظاهرية فقط. "
            "لا تثبت الصور نسبة الرطوبة، أو وجود السموم الفطرية، أو الجودة المخبرية؛ "
            "تتطلب هذه المؤشرات قياساً مخبرياً أو أجهزة قياس موثوقة."
        ),
        "notes_received": notes,
    }
