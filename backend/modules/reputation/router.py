"""Reputation & Disputes router (Decisions 4, 6, 22)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.audit import record_audit
from backend.core.database import get_db
from backend.core.enums import DisputeStatus, TransactionStatus, UserRole
from backend.core.security import get_current_user, require_roles
from backend.models.entities import Commission, Dispute, Evidence, Review, Transaction, User
from backend.schemas.api_schemas import DisputeIn, DisputeUpdateIn, EvidenceIn, ReviewIn

router = APIRouter(prefix="/reputation", tags=["Disputes & Reputation"])


@router.get("/disputes")
def list_disputes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Dispute)
    if user.role != UserRole.ADMIN.value:
        q = q.filter(Dispute.opened_by_user_id == user.id)
    rows = q.order_by(Dispute.id.desc()).all()
    users = {u.id: u.full_name for u in db.query(User).all()}
    return {
        "disputes": [
            {
                "id": d.id,
                "transaction_id": d.transaction_id,
                "opened_by_name": users.get(d.opened_by_user_id, ""),
                "reason": d.reason,
                "description": d.description,
                "response_text": d.response_text,
                "deadline_date": d.deadline_date,
                "status": d.status,
                "admin_decision": d.admin_decision,
                "reopen_count": d.reopen_count,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ]
    }


@router.post("/disputes", status_code=201)
def open_dispute(payload: DisputeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 3 & 4: Opening a dispute marks transaction Disputed and freezes commission."""
    tx = db.get(Transaction, payload.transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    if user.role != UserRole.ADMIN.value and user.id not in {tx.seller_user_id, tx.buyer_user_id}:
        raise HTTPException(status_code=403, detail="فقط أطراف الصفقة يمكنهم فتح نزاع.")

    deadline = (datetime.now(timezone.utc) + timedelta(days=7)).date().isoformat()
    d = Dispute(
        transaction_id=tx.id,
        opened_by_user_id=user.id,
        reason=payload.reason,
        description=payload.description,
        deadline_date=deadline,
        status=DisputeStatus.OPEN.value,
    )
    db.add(d)
    tx.status = TransactionStatus.DISPUTED.value
    comm = db.query(Commission).filter(Commission.transaction_id == tx.id).first()
    if comm:
        comm.status = "Frozen"
    db.flush()
    record_audit(db, action="dispute.opened_commission_frozen", entity_type="Dispute", entity_id=d.id, actor_user_id=user.id, actor_role=user.role, details={"transaction_id": tx.id})
    db.commit()
    db.refresh(d)
    return {"id": d.id, "status": d.status, "transaction_status": tx.status, "commission_status": comm.status if comm else None, "deadline_date": deadline}


@router.patch("/disputes/{dispute_id}")
def update_dispute(
    dispute_id: int,
    payload: DisputeUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Decision 6: Brokers CANNOT resolve disputes. Only Admins decide resolutions."""
    d = db.get(Dispute, dispute_id)
    if not d:
        raise HTTPException(status_code=404, detail="النزاع غير موجود.")
    allowed = {s.value for s in DisputeStatus}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="حالة نزاع غير صالحة.")
    if payload.status in (DisputeStatus.RESOLVED.value, DisputeStatus.CLOSED.value) and user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=403, detail="القرار 6: فقط الإدارة تحسم النزاعات (الوسيط لا يحسم النزاعات).")

    d.status = payload.status
    if payload.response_text:
        d.response_text = payload.response_text
    if payload.admin_decision and user.role == UserRole.ADMIN.value:
        d.admin_decision = payload.admin_decision
        d.decided_by_admin_id = user.id
    if payload.status == DisputeStatus.REOPENED.value:
        d.reopen_count += 1
        comm = db.query(Commission).filter(Commission.transaction_id == d.transaction_id).first()
        if comm:
            comm.status = "Frozen"
    record_audit(db, action="dispute.updated", entity_type="Dispute", entity_id=d.id, actor_user_id=user.id, actor_role=user.role, details={"status": d.status})
    db.commit()
    return {"id": d.id, "status": d.status, "reopen_count": d.reopen_count}


@router.post("/disputes/{dispute_id}/evidence", status_code=201)
def add_evidence(dispute_id: int, payload: EvidenceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.get(Dispute, dispute_id):
        raise HTTPException(status_code=404, detail="النزاع غير موجود.")
    ev = Evidence(dispute_id=dispute_id, submitted_by_user_id=user.id, **payload.model_dump())
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return {"id": ev.id, "file_ref": ev.file_ref}


@router.post("/reviews", status_code=201)
def submit_review(payload: ReviewIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 22: Mutual 1–5 rating after Completed only; prevents duplicate reviews."""
    tx = db.get(Transaction, payload.transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    if tx.status != TransactionStatus.COMPLETED.value:
        raise HTTPException(status_code=400, detail="القرار 22: لا يُسمح بالتقييم إلا بعد اكتمال الصفقة.")
    if user.id == tx.seller_user_id:
        reviewee_id = tx.buyer_user_id
    elif user.id == tx.buyer_user_id:
        reviewee_id = tx.seller_user_id
    else:
        raise HTTPException(status_code=403, detail="فقط أطراف الصفقة يمكنهم التقييم.")

    dup = db.query(Review).filter(Review.transaction_id == tx.id, Review.reviewer_user_id == user.id).first()
    if dup:
        raise HTTPException(status_code=409, detail="لقد قمت بتقييم هذه الصفقة مسبقاً (يُمنع التكرار).")

    rev = Review(
        transaction_id=tx.id,
        reviewer_user_id=user.id,
        reviewee_user_id=reviewee_id,
        rating=payload.rating,
        quality_score=payload.quality_score,
        punctuality_score=payload.punctuality_score,
        communication_score=payload.communication_score,
        comment=payload.comment,
    )
    db.add(rev)
    db.commit()
    db.refresh(rev)
    return {"id": rev.id, "rating": rev.rating, "reviewee_user_id": reviewee_id}


@router.get("/users/{user_id}/summary")
def reputation_summary(user_id: int, db: Session = Depends(get_db)):
    revs = db.query(Review).filter(Review.reviewee_user_id == user_id).all()
    if not revs:
        return {"user_id": user_id, "review_count": 0, "average_rating": None, "reviews": []}
    avg = round(sum(r.rating for r in revs) / len(revs), 2)
    return {
        "user_id": user_id,
        "review_count": len(revs),
        "average_rating": avg,
        "reviews": [{"id": r.id, "rating": r.rating, "comment": r.comment, "created_at": r.created_at.isoformat()} for r in revs],
    }
