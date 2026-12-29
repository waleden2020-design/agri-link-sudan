"""Matching router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.models.entities import Crop, Listing, MatchResult, PurchaseRequest, State
from backend.modules.matching.service import compute_match

router = APIRouter(prefix="/matching", tags=["Matching"])


@router.get("/request/{request_id}")
def match_for_request(request_id: int, limit: int = 10, persist: bool = True, db: Session = Depends(get_db)):
    req = db.get(PurchaseRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="طلب الشراء غير موجود.")
    listings = db.query(Listing).filter(Listing.status == "Active").all()
    coords = {s.name_ar: (s.latitude, s.longitude) for s in db.query(State).all()}
    crops = {c.id: c.name_ar for c in db.query(Crop).all()}

    results = []
    for lst in listings:
        m = compute_match(lst, req, coords)
        if persist:
            existing = (
                db.query(MatchResult)
                .filter(MatchResult.request_id == req.id, MatchResult.listing_id == lst.id)
                .first()
            )
            if existing:
                existing.total_score = m["total_score"]
                existing.breakdown_json = m["breakdown_json"]
                existing.missing_fields_json = m["missing_fields_json"]
                existing.explanation_ar = m["explanation_ar"]
            else:
                db.add(
                    MatchResult(
                        request_id=req.id,
                        listing_id=lst.id,
                        total_score=m["total_score"],
                        breakdown_json=m["breakdown_json"],
                        missing_fields_json=m["missing_fields_json"],
                        explanation_ar=m["explanation_ar"],
                    )
                )
        results.append(
            {
                **{k: v for k, v in m.items() if k not in ("breakdown_json", "missing_fields_json")},
                "listing_summary": {
                    "id": lst.id,
                    "crop_name_ar": crops.get(lst.crop_id, ""),
                    "variety": lst.variety,
                    "grade": lst.grade,
                    "quantity": lst.quantity,
                    "unit": lst.unit,
                    "asking_price": lst.asking_price,
                    "currency": lst.currency,
                    "state_name": lst.state_name,
                    "available_from": lst.available_from,
                },
            }
        )
    if persist:
        db.commit()
    results.sort(key=lambda x: x["total_score"], reverse=True)
    return {"request_id": request_id, "count": len(results[:limit]), "matches": results[:limit]}


@router.get("/listing/{listing_id}")
def match_for_listing(listing_id: int, limit: int = 10, db: Session = Depends(get_db)):
    lst = db.get(Listing, listing_id)
    if not lst:
        raise HTTPException(status_code=404, detail="العرض غير موجود.")
    reqs = db.query(PurchaseRequest).filter(PurchaseRequest.status == "Open").all()
    coords = {s.name_ar: (s.latitude, s.longitude) for s in db.query(State).all()}
    crops = {c.id: c.name_ar for c in db.query(Crop).all()}

    results = []
    for req in reqs:
        m = compute_match(lst, req, coords)
        results.append(
            {
                **{k: v for k, v in m.items() if k not in ("breakdown_json", "missing_fields_json")},
                "request_summary": {
                    "id": req.id,
                    "crop_name_ar": crops.get(req.crop_id, ""),
                    "quantity": req.quantity,
                    "unit": req.unit,
                    "target_price": req.target_price,
                    "currency": req.currency,
                    "state_name": req.state_name,
                    "needed_by": req.needed_by,
                },
            }
        )
    results.sort(key=lambda x: x["total_score"], reverse=True)
    return {"listing_id": listing_id, "count": len(results[:limit]), "matches": results[:limit]}
