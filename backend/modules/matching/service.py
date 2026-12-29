"""Explainable Smart Matching Engine (Section 6 & Decision 13).

Initial experimental weights:
  - Crop & Specifications: 35%
  - Price:                 25%
  - Quantity:              20%
  - Location:              10%
  - Delivery Date:         10%
Rule: Missing fields are NEVER counted as positive matches (score = 0.0 for missing component).
"""
from __future__ import annotations

import json
from datetime import date
from typing import Optional

from backend.core.config import settings
from backend.core.units import price_per_kg, to_kg

GRADE_RANK = {"A+": 5, "A": 4, "B": 3, "C": 2, "D": 1}


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(val[:10])
    except ValueError:
        return None


def compute_match(listing, request, state_coords: dict[str, tuple[float, float]] | None = None) -> dict:
    """Compute explainable match score (0–100) between a Listing and a PurchaseRequest."""
    w = settings.matching_weights
    missing_fields: list[str] = []
    reasons_ar: list[str] = []
    reasons_en: list[str] = []

    # 1) Crop & Specifications (35%)
    spec_score = 0.0
    if listing.crop_id != request.crop_id:
        spec_score = 0.0
        reasons_ar.append("اختلاف المحصول الأساسي")
        reasons_en.append("Different primary crop")
    else:
        sub_scores = [0.55]  # exact crop match
        # Variety match
        if request.preferred_variety:
            if listing.variety:
                if request.preferred_variety.strip().lower() in listing.variety.strip().lower():
                    sub_scores.append(0.20)
                    reasons_ar.append(f"تطابق الصنف ({listing.variety})")
                else:
                    sub_scores.append(0.05)
            else:
                missing_fields.append("listing.variety")
        else:
            sub_scores.append(0.20)

        # Grade match
        if request.min_grade:
            if listing.grade:
                lg = GRADE_RANK.get(listing.grade.upper(), 0)
                rg = GRADE_RANK.get(request.min_grade.upper(), 0)
                if lg >= rg:
                    sub_scores.append(0.15)
                    reasons_ar.append(f"درجة الجودة مطابقة ({listing.grade})")
                else:
                    sub_scores.append(0.03)
            else:
                missing_fields.append("listing.grade")
        else:
            sub_scores.append(0.15)

        # Moisture match (missing moisture is NOT treated as positive!)
        if request.max_moisture_pct is not None:
            if listing.moisture_pct is not None:
                if listing.moisture_pct <= request.max_moisture_pct:
                    sub_scores.append(0.10)
                    reasons_ar.append(f"الرطوبة ضمن الحد ({listing.moisture_pct}%)")
                else:
                    sub_scores.append(0.0)
            else:
                missing_fields.append("listing.moisture_pct")
                reasons_ar.append("نسبة الرطوبة غير متوفرة ولم تُحتسب كمطابقة إيجابية")
        else:
            sub_scores.append(0.10)

        spec_score = min(1.0, sum(sub_scores))

    # 2) Price (25%) — compare per kg when possible, preserving original units
    l_ppkg = price_per_kg(listing.asking_price, listing.unit, listing.weight_per_unit_kg)
    r_ppkg = price_per_kg(request.target_price, request.unit, request.weight_per_unit_kg)
    price_score = 0.0
    if l_ppkg is None or r_ppkg is None:
        if l_ppkg is None:
            missing_fields.append("listing.weight_per_unit_kg")
        if r_ppkg is None:
            missing_fields.append("request.weight_per_unit_kg")
        reasons_ar.append("تعذرت مقارنة السعر لعدم تحديد وزن الوحدة (جوال/كيس)")
    elif listing.currency != request.currency:
        missing_fields.append("currency_mismatch")
        reasons_ar.append("اختلاف العملة بين العرض والطلب")
    else:
        if l_ppkg <= r_ppkg:
            price_score = 1.0
            reasons_ar.append("السعر المطلوب ضمن السعر المستهدف للمشتري")
        else:
            over_ratio = (l_ppkg - r_ppkg) / max(r_ppkg, 1e-6)
            price_score = max(0.0, round(1.0 - (over_ratio / 0.30), 4))
            reasons_ar.append(f"السعر أعلى بنسبة {over_ratio*100:.1f}% من المستهدف")

    # 3) Quantity (20%)
    l_kg = to_kg(listing.quantity, listing.unit, listing.weight_per_unit_kg)
    r_kg = to_kg(request.quantity, request.unit, request.weight_per_unit_kg)
    qty_score = 0.0
    if l_kg is None or r_kg is None:
        missing_fields.append("quantity_weight_undefined")
        reasons_ar.append("لا يمكن مطابقة الكمية بدون وزن محدد للوحدة")
    elif l_kg >= r_kg:
        qty_score = 1.0
        reasons_ar.append("الكمية المتوفرة تغطي كامل الطلب")
    else:
        qty_score = max(0.0, round(l_kg / max(r_kg, 1e-6), 4))
        reasons_ar.append(f"الكمية المتوفرة تغطي {qty_score*100:.0f}% من الطلب")

    # 4) Location (10%)
    loc_score = 0.0
    if not listing.state_name or not request.state_name:
        missing_fields.append("location.state_name")
    elif listing.state_name == request.state_name:
        if listing.locality_name and request.locality_name and listing.locality_name == request.locality_name:
            loc_score = 1.0
            reasons_ar.append(f"نفس الولاية والمحلية ({listing.state_name})")
        else:
            loc_score = 0.85
            reasons_ar.append(f"نفس الولاية ({listing.state_name})")
    elif state_coords and listing.state_name in state_coords and request.state_name in state_coords:
        import math

        lat1, lon1 = state_coords[listing.state_name]
        lat2, lon2 = state_coords[request.state_name]
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
        km = 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        loc_score = max(0.1, round(1.0 - min(km, 1000.0) / 1000.0, 4))
        reasons_ar.append(f"المسافة التقريبية بين الولايتين ~{km:.0f} كم")
    else:
        loc_score = 0.25

    # 5) Delivery Date (10%)
    avail = _parse_iso_date(listing.available_from)
    needed = _parse_iso_date(request.needed_by)
    date_score = 0.0
    if avail is None or needed is None:
        missing_fields.append("delivery_date")
    elif avail <= needed:
        date_score = 1.0
        reasons_ar.append("موعد التوفر مناسب قبل تاريخ الحاجة")
    else:
        delay_days = (avail - needed).days
        date_score = max(0.0, round(1.0 - (delay_days / 30.0), 4))
        reasons_ar.append(f"تأخر التوفر بمقدار {delay_days} يوماً")

    weighted = {
        "crop_and_specs": {"raw": round(spec_score, 4), "weight": w.crop_and_specs, "points": round(spec_score * w.crop_and_specs * 100, 2)},
        "price": {"raw": round(price_score, 4), "weight": w.price, "points": round(price_score * w.price * 100, 2)},
        "quantity": {"raw": round(qty_score, 4), "weight": w.quantity, "points": round(qty_score * w.quantity * 100, 2)},
        "location": {"raw": round(loc_score, 4), "weight": w.location, "points": round(loc_score * w.location * 100, 2)},
        "delivery_date": {"raw": round(date_score, 4), "weight": w.delivery_date, "points": round(date_score * w.delivery_date * 100, 2)},
    }
    total_score = round(sum(v["points"] for v in weighted.values()), 2)

    if listing.crop_id != request.crop_id:
        total_score = min(total_score, 20.0)

    return {
        "listing_id": listing.id,
        "request_id": request.id,
        "total_score": total_score,
        "weights_note": "أوزان أولية تجريبية (Decision 13): 35% مواصفات، 25% سعر، 20% كمية، 10% موقع، 10% موعد.",
        "breakdown": weighted,
        "missing_fields": sorted(set(missing_fields)),
        "explanation_ar": "؛ ".join(reasons_ar) if reasons_ar else "تطابق أولي محدود.",
        "breakdown_json": json.dumps(weighted, ensure_ascii=False),
        "missing_fields_json": json.dumps(sorted(set(missing_fields)), ensure_ascii=False),
    }
