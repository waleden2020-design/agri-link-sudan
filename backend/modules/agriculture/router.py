"""Geography & Agriculture router: States (all 18), Localities, Crops, Organizations, Farms."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.enums import UserRole
from backend.core.security import get_current_user, require_roles
from backend.models.entities import Crop, CropSpecification, Farm, Locality, Organization, State, User
from backend.schemas.api_schemas import FarmIn, OrganizationIn

router = APIRouter(prefix="/agriculture", tags=["Agriculture & Geography"])


@router.get("/states")
def list_states(pilot_only: bool = False, db: Session = Depends(get_db)):
    q = db.query(State)
    if pilot_only:
        q = q.filter(State.is_pilot.is_(True))
    states = q.order_by(State.is_pilot.desc(), State.name_ar.asc()).all()
    localities_map: dict[int, list[dict]] = {}
    for loc in db.query(Locality).all():
        localities_map.setdefault(loc.state_id, []).append(
            {"id": loc.id, "name_ar": loc.name_ar, "name_en": loc.name_en}
        )
    return {
        "total": len(states),
        "states": [
            {
                "id": s.id,
                "code": s.code,
                "name_ar": s.name_ar,
                "name_en": s.name_en,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "region_ar": s.region_ar,
                "is_pilot": s.is_pilot,
                "is_enabled": s.is_enabled,
                "localities": localities_map.get(s.id, []),
            }
            for s in states
        ],
    }


@router.get("/crops")
def list_crops(db: Session = Depends(get_db)):
    crops = db.query(Crop).order_by(Crop.id.asc()).all()
    specs_map: dict[int, list[dict]] = {}
    for sp in db.query(CropSpecification).all():
        specs_map.setdefault(sp.crop_id, []).append(
            {
                "id": sp.id,
                "variety_ar": sp.variety_ar,
                "variety_en": sp.variety_en,
                "grade": sp.grade,
                "typical_moisture_pct": sp.typical_moisture_pct,
                "typical_purity_pct": sp.typical_purity_pct,
                "color_ar": sp.color_ar,
            }
        )
    return {
        "crops": [
            {
                "id": c.id,
                "code": c.code,
                "name_ar": c.name_ar,
                "name_en": c.name_en,
                "category_ar": c.category_ar,
                "is_pilot_crop": c.is_pilot_crop,
                "default_unit": c.default_unit,
                "specifications": specs_map.get(c.id, []),
            }
            for c in crops
        ]
    }


@router.get("/organizations")
def list_organizations(db: Session = Depends(get_db)):
    orgs = db.query(Organization).order_by(Organization.id.asc()).all()
    return {
        "organizations": [
            {
                "id": o.id,
                "name_ar": o.name_ar,
                "name_en": o.name_en,
                "org_type": o.org_type,
                "state_name": o.state_name,
                "verification_status": o.verification_status,
            }
            for o in orgs
        ]
    }


@router.post("/organizations", status_code=201)
def create_organization(
    payload: OrganizationIn,
    user: User = Depends(require_roles(UserRole.AGRICULTURAL_ORGANIZATION, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    org = Organization(**payload.model_dump())
    db.add(org)
    db.commit()
    db.refresh(org)
    return {"id": org.id, "name_ar": org.name_ar, "verification_status": org.verification_status}


@router.get("/farms")
def list_farms(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Farm)
    if user.role == UserRole.ADMIN.value:
        farms = q.all()
    elif user.role == UserRole.AGRICULTURAL_ORGANIZATION.value and user.organization_id:
        farms = q.filter(Farm.organization_id == user.organization_id).all()
    else:
        farms = q.filter(Farm.owner_user_id == user.id).all()
    return {
        "farms": [
            {
                "id": f.id,
                "name": f.name,
                "state_name": f.state_name,
                "locality_name": f.locality_name,
                "area_feddan": f.area_feddan,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "season": f.season,
            }
            for f in farms
        ]
    }


@router.post("/farms", status_code=201)
def create_farm(payload: FarmIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    farm = Farm(owner_user_id=user.id, organization_id=user.organization_id, **payload.model_dump())
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return {"id": farm.id, "name": farm.name, "state_name": farm.state_name}
