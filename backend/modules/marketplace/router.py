"""Marketplace router: Listings, Purchase Requests, Search/Filter/Sort, Comparison, CSV Export & Price Observations."""
from __future__ import annotations

import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.core.audit import record_audit
from backend.core.database import get_db
from backend.core.enums import UserRole
from backend.core.security import check_abac_access, get_current_user
from backend.core.units import UNIT_LABELS, price_per_kg, to_kg
from backend.models.entities import Crop, Listing, PriceObservation, PurchaseRequest, User
from backend.schemas.api_schemas import ListingIn, ListingUpdateIn, PriceObservationIn, PurchaseRequestIn

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])


def _serialize_listing(l: Listing, crops: dict[int, Crop], users: dict[int, User]) -> dict:
    crop = crops.get(l.crop_id)
    seller = users.get(l.seller_user_id)
    return {
        "id": l.id,
        "seller_user_id": l.seller_user_id,
        "seller_name": seller.full_name if seller else "",
        "seller_verified": seller.verification_status == "Verified" if seller else False,
        "crop_id": l.crop_id,
        "crop_name_ar": crop.name_ar if crop else "",
        "crop_name_en": crop.name_en if crop else "",
        "variety": l.variety,
        "grade": l.grade,
        "purity_pct": l.purity_pct,
        "moisture_pct": l.moisture_pct,
        "moisture_source": l.moisture_source,
        "color": l.color,
        "quantity": l.quantity,
        "unit": l.unit,
        "unit_label_ar": UNIT_LABELS.get(l.unit, {}).get("ar", l.unit),
        "weight_per_unit_kg": l.weight_per_unit_kg,
        "quantity_kg_equivalent": to_kg(l.quantity, l.unit, l.weight_per_unit_kg),
        "asking_price": l.asking_price,
        "price_per_kg_equivalent": price_per_kg(l.asking_price, l.unit, l.weight_per_unit_kg),
        "currency": l.currency,
        "state_name": l.state_name,
        "locality_name": l.locality_name,
        "latitude": l.latitude,
        "longitude": l.longitude,
        "available_from": l.available_from,
        "description": l.description,
        "status": l.status,
        "created_at": l.created_at.isoformat(),
    }


def _serialize_request(r: PurchaseRequest, crops: dict[int, Crop], users: dict[int, User]) -> dict:
    crop = crops.get(r.crop_id)
    buyer = users.get(r.buyer_user_id)
    return {
        "id": r.id,
        "buyer_user_id": r.buyer_user_id,
        "buyer_name": buyer.full_name if buyer else "",
        "crop_id": r.crop_id,
        "crop_name_ar": crop.name_ar if crop else "",
        "crop_name_en": crop.name_en if crop else "",
        "preferred_variety": r.preferred_variety,
        "min_grade": r.min_grade,
        "max_moisture_pct": r.max_moisture_pct,
        "quantity": r.quantity,
        "unit": r.unit,
        "unit_label_ar": UNIT_LABELS.get(r.unit, {}).get("ar", r.unit),
        "weight_per_unit_kg": r.weight_per_unit_kg,
        "target_price": r.target_price,
        "currency": r.currency,
        "state_name": r.state_name,
        "locality_name": r.locality_name,
        "needed_by": r.needed_by,
        "notes": r.notes,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
    }


@router.get("/listings")
def list_listings(
    crop_id: Optional[int] = None,
    state_name: Optional[str] = None,
    grade: Optional[str] = None,
    status: Optional[str] = "Active",
    max_price: Optional[float] = None,
    search: Optional[str] = None,
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|qty_desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Listing)
    if status and status != "all":
        q = q.filter(Listing.status == status)
    if crop_id:
        q = q.filter(Listing.crop_id == crop_id)
    if state_name:
        q = q.filter(Listing.state_name == state_name)
    if grade:
        q = q.filter(Listing.grade == grade)
    if max_price is not None:
        q = q.filter(Listing.asking_price <= max_price)
    if search:
        like = f"%{search}%"
        q = q.filter((Listing.variety.ilike(like)) | (Listing.description.ilike(like)) | (Listing.state_name.ilike(like)))

    if sort_by == "price_asc":
        q = q.order_by(Listing.asking_price.asc())
    elif sort_by == "price_desc":
        q = q.order_by(Listing.asking_price.desc())
    elif sort_by == "qty_desc":
        q = q.order_by(Listing.quantity.desc())
    else:
        q = q.order_by(Listing.id.desc())

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_listing(l, crops, users) for l in items],
    }


@router.post("/listings", status_code=201)
def create_listing(payload: ListingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.client_mutation_id:
        existing = db.query(Listing).filter(Listing.client_mutation_id == payload.client_mutation_id).first()
        if existing:
            crops = {c.id: c for c in db.query(Crop).all()}
            users = {u.id: u for u in db.query(User).all()}
            return {"duplicate": True, "item": _serialize_listing(existing, crops, users)}
    if not db.get(Crop, payload.crop_id):
        raise HTTPException(status_code=404, detail="المحصول غير موجود.")
    lst = Listing(
        seller_user_id=user.id,
        organization_id=user.organization_id,
        **payload.model_dump(),
    )
    db.add(lst)
    db.flush()
    record_audit(db, action="listing.created", entity_type="Listing", entity_id=lst.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(lst)
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {"duplicate": False, "item": _serialize_listing(lst, crops, users)}


@router.patch("/listings/{listing_id}")
def update_listing(
    listing_id: int,
    payload: ListingUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lst = db.get(Listing, listing_id)
    if not lst:
        raise HTTPException(status_code=404, detail="العرض غير موجود.")
    if not check_abac_access(user, owner_user_id=lst.seller_user_id, resource_org_id=lst.organization_id):
        raise HTTPException(status_code=403, detail="لا يمكنك تعديل هذا العرض.")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(lst, k, v)
    record_audit(db, action="listing.updated", entity_type="Listing", entity_id=lst.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {"item": _serialize_listing(lst, crops, users)}


@router.get("/listings/compare")
def compare_listings(ids: str = Query(..., description="Comma-separated listing IDs"), db: Session = Depends(get_db)):
    id_list = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    items = db.query(Listing).filter(Listing.id.in_(id_list)).all()
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {"comparison": [_serialize_listing(l, crops, users) for l in items]}


@router.get("/listings/export/csv")
def export_listings_csv(db: Session = Depends(get_db)):
    items = db.query(Listing).filter(Listing.status == "Active").order_by(Listing.id.desc()).all()
    crops = {c.id: c for c in db.query(Crop).all()}
    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM for proper Arabic display in Excel
    writer = csv.writer(buf)
    writer.writerow(["ID", "المحصول", "الصنف", "الدرجة", "الكمية", "الوحدة", "السعر", "العملة", "الولاية", "تاريخ التوفر", "الحالة"])
    for l in items:
        c = crops.get(l.crop_id)
        writer.writerow([l.id, c.name_ar if c else "", l.variety or "", l.grade or "", l.quantity, l.unit, l.asking_price, l.currency, l.state_name, l.available_from, l.status])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=agri_link_sudan_listings.csv"},
    )


@router.get("/requests")
def list_requests(
    crop_id: Optional[int] = None,
    state_name: Optional[str] = None,
    status: Optional[str] = "Open",
    db: Session = Depends(get_db),
):
    q = db.query(PurchaseRequest)
    if status and status != "all":
        q = q.filter(PurchaseRequest.status == status)
    if crop_id:
        q = q.filter(PurchaseRequest.crop_id == crop_id)
    if state_name:
        q = q.filter(PurchaseRequest.state_name == state_name)
    items = q.order_by(PurchaseRequest.id.desc()).all()
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {"total": len(items), "items": [_serialize_request(r, crops, users) for r in items]}


@router.post("/requests", status_code=201)
def create_request(payload: PurchaseRequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.client_mutation_id:
        existing = db.query(PurchaseRequest).filter(PurchaseRequest.client_mutation_id == payload.client_mutation_id).first()
        if existing:
            crops = {c.id: c for c in db.query(Crop).all()}
            users = {u.id: u for u in db.query(User).all()}
            return {"duplicate": True, "item": _serialize_request(existing, crops, users)}
    if not db.get(Crop, payload.crop_id):
        raise HTTPException(status_code=404, detail="المحصول غير موجود.")
    req = PurchaseRequest(
        buyer_user_id=user.id,
        organization_id=user.organization_id,
        **payload.model_dump(),
    )
    db.add(req)
    db.flush()
    record_audit(db, action="request.created", entity_type="PurchaseRequest", entity_id=req.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(req)
    crops = {c.id: c for c in db.query(Crop).all()}
    users = {u.id: u for u in db.query(User).all()}
    return {"duplicate": False, "item": _serialize_request(req, crops, users)}


@router.get("/price-observations")
def list_price_observations(crop_id: Optional[int] = None, state_name: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(PriceObservation)
    if crop_id:
        q = q.filter(PriceObservation.crop_id == crop_id)
    if state_name:
        q = q.filter(PriceObservation.state_name == state_name)
    rows = q.order_by(PriceObservation.observed_date.desc()).all()
    crops = {c.id: c.name_ar for c in db.query(Crop).all()}
    return {
        "observations": [
            {
                "id": o.id,
                "crop_id": o.crop_id,
                "crop_name_ar": crops.get(o.crop_id, ""),
                "state_name": o.state_name,
                "market_name": o.market_name,
                "grade": o.grade,
                "price_per_ton_sdg": o.price_per_ton_sdg,
                "observed_date": o.observed_date,
                "source_name": o.source_name,
                "source_type": o.source_type,
                "quality_flag": o.quality_flag,
            }
            for o in rows
        ]
    }


@router.post("/price-observations", status_code=201)
def add_price_observation(
    payload: PriceObservationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obs = PriceObservation(**payload.model_dump())
    db.add(obs)
    record_audit(db, action="price_observation.added", entity_type="PriceObservation", actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(obs)
    return {"id": obs.id, "observed_date": obs.observed_date}
