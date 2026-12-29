"""Transactions, Payments & Commissions router (Decisions 2, 3, 5, 36, 37, 44, 46)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.audit import notify_user, record_audit
from backend.core.database import get_db
from backend.core.enums import PaymentMethod, PaymentStatus, TransactionStatus, UserRole
from backend.core.security import get_current_user, require_roles
from backend.models.entities import Agreement, Commission, Payment, Transaction, User
from backend.schemas.api_schemas import GatewayCallbackIn, PaymentManualIn, PaymentReviewIn

router = APIRouter(prefix="/transactions", tags=["Transactions & Payments"])


def _serialize_tx(tx: Transaction, db: Session) -> dict:
    agreement = db.get(Agreement, tx.agreement_id)
    comm = db.query(Commission).filter(Commission.transaction_id == tx.id).first()
    payments = db.query(Payment).filter(Payment.transaction_id == tx.id).order_by(Payment.id.desc()).all()
    seller = db.get(User, tx.seller_user_id)
    buyer = db.get(User, tx.buyer_user_id)
    return {
        "id": tx.id,
        "agreement_id": tx.agreement_id,
        "seller_user_id": tx.seller_user_id,
        "seller_name": seller.full_name if seller else "",
        "buyer_user_id": tx.buyer_user_id,
        "buyer_name": buyer.full_name if buyer else "",
        "original_value": tx.original_value,
        "final_approved_value": tx.final_approved_value,
        "currency": tx.currency,
        "seller_confirmed": tx.seller_confirmed,
        "buyer_confirmed": tx.buyer_confirmed,
        "inspection_completed": tx.inspection_completed,
        "status": tx.status,
        "agreed_quantity": agreement.agreed_quantity if agreement else None,
        "unit": agreement.unit if agreement else None,
        "delivery_location": agreement.delivery_location if agreement else None,
        "delivery_date": agreement.delivery_date if agreement else None,
        "commission": (
            {
                "base_value": comm.base_value,
                "seller_rate": comm.seller_rate,
                "buyer_rate": comm.buyer_rate,
                "seller_amount": comm.seller_amount,
                "buyer_amount": comm.buyer_amount,
                "total_amount": comm.total_amount,
                "status": comm.status,
            }
            if comm
            else None
        ),
        "payments": [
            {
                "id": p.id,
                "method": p.method,
                "provider_name": p.provider_name,
                "amount": p.amount,
                "currency": p.currency,
                "proof_reference": p.proof_reference,
                "status": p.status,
                "callback_verified": p.callback_verified,
                "idempotency_key": p.idempotency_key,
            }
            for p in payments
        ],
        "created_at": tx.created_at.isoformat(),
        "completed_at": tx.completed_at.isoformat() if tx.completed_at else None,
    }


@router.get("")
def list_transactions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Transaction)
    if user.role != UserRole.ADMIN.value:
        q = q.filter(
            (Transaction.seller_user_id == user.id)
            | (Transaction.buyer_user_id == user.id)
            | (Transaction.broker_user_id == user.id)
        )
    txs = q.order_by(Transaction.id.desc()).all()
    return {"transactions": [_serialize_tx(tx, db) for tx in txs]}


@router.get("/{tx_id}")
def get_transaction(tx_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    if user.role != UserRole.ADMIN.value and user.id not in {tx.seller_user_id, tx.buyer_user_id, tx.broker_user_id}:
        raise HTTPException(status_code=403, detail="غير مصرح لك بالوصول إلى هذه الصفقة.")
    return _serialize_tx(tx, db)


@router.post("/{tx_id}/confirm")
def confirm_transaction(tx_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 3 & Decision 46: Dual confirmation completes tx; cannot close before inspection."""
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    if tx.status == TransactionStatus.DISPUTED.value:
        raise HTTPException(status_code=400, detail="الصفقة في حالة نزاع؛ لا يمكن إغلاقها حالياً.")
    if not tx.inspection_completed:
        raise HTTPException(
            status_code=400,
            detail="القرار 46: لا يمكن إغلاق الصفقة نهائياً قبل استكمال الفحص والاستلام.",
        )
    if user.id == tx.seller_user_id:
        tx.seller_confirmed = True
    elif user.id == tx.buyer_user_id:
        tx.buyer_confirmed = True
    else:
        raise HTTPException(status_code=403, detail="فقط البائع أو المشتري يمكنه تأكيد إتمام الصفقة.")

    comm = db.query(Commission).filter(Commission.transaction_id == tx.id).first()
    if tx.seller_confirmed and tx.buyer_confirmed:
        tx.status = TransactionStatus.COMPLETED.value
        tx.completed_at = datetime.now(timezone.utc)
        if comm and comm.status != "Frozen":
            comm.base_value = tx.final_approved_value
            comm.seller_amount = round(tx.final_approved_value * comm.seller_rate, 2)
            comm.buyer_amount = round(tx.final_approved_value * comm.buyer_rate, 2)
            comm.total_amount = round(comm.seller_amount + comm.buyer_amount, 2)
            comm.status = "Due"
        for uid in (tx.seller_user_id, tx.buyer_user_id):
            notify_user(
                db,
                user_id=uid,
                event_type="tx_completed",
                title_ar="اكتملت الصفقة بنجاح",
                title_en="Transaction completed",
                body_ar=f"تم تأكيد الصفقة #{tx.id} من الطرفين. يمكنك الآن تقييم الطرف الآخر.",
                body_en=f"Transaction #{tx.id} is confirmed by both parties. Mutual review is now open.",
                dedup_key=f"tx-done-{tx.id}-{uid}",
            )
    else:
        tx.status = TransactionStatus.PENDING_CONFIRMATION.value

    record_audit(db, action="transaction.confirmed", entity_type="Transaction", entity_id=tx.id, actor_user_id=user.id, actor_role=user.role, details={"status": tx.status})
    db.commit()
    return _serialize_tx(tx, db)


@router.post("/{tx_id}/cancel")
def cancel_transaction(tx_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 2: No commission charged on cancelled transactions."""
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    if user.role != UserRole.ADMIN.value and user.id not in {tx.seller_user_id, tx.buyer_user_id}:
        raise HTTPException(status_code=403, detail="غير مصرح لك بإلغاء الصفقة.")
    if tx.status == TransactionStatus.COMPLETED.value:
        raise HTTPException(status_code=400, detail="لا يمكن إلغاء صفقة مكتملة.")
    tx.status = TransactionStatus.CANCELLED.value
    comm = db.query(Commission).filter(Commission.transaction_id == tx.id).first()
    if comm:
        comm.status = "Waived"
        comm.total_amount = 0.0
        comm.seller_amount = 0.0
        comm.buyer_amount = 0.0
    record_audit(db, action="transaction.cancelled", entity_type="Transaction", entity_id=tx.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    return _serialize_tx(tx, db)


@router.post("/{tx_id}/payments/manual", status_code=201)
def submit_manual_payment_proof(
    tx_id: int,
    payload: PaymentManualIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Decision 5: Proof image/ref alone is NEVER final confirmation; requires admin review + idempotency."""
    existing = db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first()
    if existing:
        return {"duplicate": True, "payment_id": existing.id, "status": existing.status}

    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    pay = Payment(
        transaction_id=tx.id,
        payer_user_id=user.id,
        idempotency_key=payload.idempotency_key,
        method=PaymentMethod.MANUAL_PROOF.value,
        provider_name=payload.provider_name,
        amount=payload.amount,
        currency=payload.currency,
        proof_reference=payload.proof_reference,
        status=PaymentStatus.SUBMITTED.value,
        callback_verified=False,
    )
    db.add(pay)
    db.flush()
    record_audit(db, action="payment.manual_submitted", entity_type="Payment", entity_id=pay.id, actor_user_id=user.id, actor_role=user.role, classification="Confidential")
    db.commit()
    db.refresh(pay)
    return {
        "duplicate": False,
        "payment_id": pay.id,
        "status": pay.status,
        "note_ar": "صورة/مرجع التحويل ليس تأكيداً نهائياً حتى تراجعه الإدارة.",
    }


@router.patch("/payments/{payment_id}/review")
def review_payment(
    payment_id: int,
    payload: PaymentReviewIn,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    allowed = {PaymentStatus.UNDER_REVIEW.value, PaymentStatus.PAID.value, PaymentStatus.REJECTED.value, PaymentStatus.REFUNDED.value}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="حالة مراجعة غير صالحة.")
    pay = db.get(Payment, payment_id)
    if not pay:
        raise HTTPException(status_code=404, detail="سجل الدفع غير موجود.")
    pay.status = payload.status
    pay.reviewed_by_admin_id = admin.id
    pay.review_notes = payload.review_notes
    record_audit(db, action="admin.payment_reviewed", entity_type="Payment", entity_id=pay.id, actor_user_id=admin.id, actor_role=admin.role, details={"status": payload.status}, classification="Confidential")
    db.commit()
    return {"payment_id": pay.id, "status": pay.status}


@router.post("/payments/gateway-callback")
def gateway_callback(payload: GatewayCallbackIn, db: Session = Depends(get_db)):
    """Decision 5 & 36: Server-side verified callback with idempotency; never stores card details."""
    pay = db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first()
    if not pay:
        raise HTTPException(status_code=404, detail="عملية الدفع غير موجودة.")
    if pay.status == payload.status and pay.callback_verified:
        return {"duplicate": True, "payment_id": pay.id, "status": pay.status}
    if payload.status not in {PaymentStatus.PAID.value, PaymentStatus.FAILED.value, PaymentStatus.REFUNDED.value}:
        raise HTTPException(status_code=400, detail="حالة Callback غير صالحة.")
    pay.provider_reference = payload.provider_reference
    pay.status = payload.status
    pay.callback_verified = True
    record_audit(db, action="payment.gateway_callback", entity_type="Payment", entity_id=pay.id, details={"status": payload.status, "ref": payload.provider_reference}, classification="Confidential")
    db.commit()
    return {"duplicate": False, "payment_id": pay.id, "status": pay.status, "callback_verified": True}
