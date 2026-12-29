"""Analytics, KPIs, State Comparisons & Audit/Governance router (Decisions 26, 53, 60)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.enums import UserRole
from backend.core.security import require_roles
from backend.models.entities import (
    AuditLog,
    Commission,
    Crop,
    Dispute,
    Listing,
    PurchaseRequest,
    RetentionPolicy,
    State,
    Transaction,
    TransportProvider,
    User,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Governance"])


@router.get("/overview")
def overview_kpis(db: Session = Depends(get_db)):
    """Role-neutral pilot KPI snapshot (offline-cacheable with sync timestamp — Decision 26)."""
    active_listings = db.query(Listing).filter(Listing.status == "Active").count()
    open_requests = db.query(PurchaseRequest).filter(PurchaseRequest.status == "Open").count()
    total_tx = db.query(Transaction).count()
    completed_tx = db.query(Transaction).filter(Transaction.status == "Completed").count()
    open_disputes = db.query(Dispute).filter(Dispute.status.in_(["Open", "Evidence Requested", "Under Review", "Reopened"])).count()
    total_users = db.query(User).count()
    verified_users = db.query(User).filter(User.verification_status == "Verified").count()
    approved_providers = db.query(TransportProvider).filter(TransportProvider.approval_status == "Approved").count()
    due_comm = db.query(func.coalesce(func.sum(Commission.total_amount), 0.0)).filter(Commission.status == "Due").scalar()
    frozen_comm = db.query(func.coalesce(func.sum(Commission.total_amount), 0.0)).filter(Commission.status == "Frozen").scalar()
    gmv = db.query(func.coalesce(func.sum(Transaction.final_approved_value), 0.0)).filter(Transaction.status != "Cancelled").scalar()

    # By state comparison
    state_rows = (
        db.query(Listing.state_name, func.count(Listing.id), func.coalesce(func.sum(Listing.quantity), 0.0))
        .filter(Listing.status == "Active")
        .group_by(Listing.state_name)
        .all()
    )
    # By crop breakdown
    crops = {c.id: c.name_ar for c in db.query(Crop).all()}
    crop_rows = (
        db.query(Listing.crop_id, func.count(Listing.id), func.coalesce(func.avg(Listing.asking_price), 0.0))
        .filter(Listing.status == "Active")
        .group_by(Listing.crop_id)
        .all()
    )

    return {
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "kpis": {
            "active_listings": active_listings,
            "open_requests": open_requests,
            "total_transactions": total_tx,
            "completed_transactions": completed_tx,
            "open_disputes": open_disputes,
            "total_users": total_users,
            "verified_users": verified_users,
            "approved_transport_providers": approved_providers,
            "total_gmv_sdg": round(float(gmv or 0.0), 2),
            "commission_due_sdg": round(float(due_comm or 0.0), 2),
            "commission_frozen_sdg": round(float(frozen_comm or 0.0), 2),
            "states_supported": db.query(State).count(),
            "pilot_states_active": db.query(State).filter(State.is_pilot.is_(True)).count(),
        },
        "by_state": [
            {"state_name": s, "listing_count": int(cnt), "total_quantity": round(float(qty), 2)}
            for s, cnt, qty in state_rows
        ],
        "by_crop": [
            {"crop_id": cid, "crop_name_ar": crops.get(cid, ""), "listing_count": int(cnt), "avg_asking_price": round(float(avg_p), 2)}
            for cid, cnt, avg_p in crop_rows
        ],
    }


@router.get("/audit-logs")
def audit_logs(
    limit: int = 50,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return {
        "logs": [
            {
                "id": r.id,
                "actor_user_id": r.actor_user_id,
                "actor_role": r.actor_role,
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "data_classification": r.data_classification,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/retention-policies")
def list_retention_policies(db: Session = Depends(get_db)):
    rows = db.query(RetentionPolicy).order_by(RetentionPolicy.id.asc()).all()
    return {
        "policies": [
            {
                "data_domain": r.data_domain,
                "classification": r.classification,
                "retention_days": r.retention_days,
                "legal_basis": r.legal_basis,
                "disposal_method": r.disposal_method,
            }
            for r in rows
        ]
    }
