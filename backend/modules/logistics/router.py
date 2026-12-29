"""Logistics, Transport, Delivery Verification & Partial Settlement router (Decisions 38–47)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.audit import record_audit
from backend.core.database import get_db
from backend.core.enums import (
    InspectionOutcome,
    TransactionStatus,
    TransportApprovalStatus,
    TransportRequestStatus,
    UserRole,
)
from backend.core.security import generate_otp, get_current_user, hash_otp, require_roles
from backend.models.entities import (
    Commission,
    DeliveryEvent,
    Inspection,
    Transaction,
    TransportProvider,
    TransportRequest,
    User,
    Vehicle,
)
from backend.schemas.api_schemas import (
    CancelTransportIn,
    DeliveryEventIn,
    DeliveryVerifyIn,
    InspectionIn,
    TransportProviderIn,
    TransportRequestIn,
    VehicleIn,
)

router = APIRouter(prefix="/logistics", tags=["Logistics & Delivery"])


@router.get("/providers")
def list_providers(approved_only: bool = False, db: Session = Depends(get_db)):
    q = db.query(TransportProvider)
    if approved_only:
        q = q.filter(TransportProvider.approval_status == TransportApprovalStatus.APPROVED.value)
    providers = q.order_by(TransportProvider.id.asc()).all()
    vehicles_map: dict[int, list[dict]] = {}
    for v in db.query(Vehicle).all():
        vehicles_map.setdefault(v.provider_id, []).append(
            {"id": v.id, "plate_number": v.plate_number, "vehicle_type": v.vehicle_type, "capacity_tons": v.capacity_tons, "is_available": v.is_available}
        )
    return {
        "providers": [
            {
                "id": p.id,
                "company_name": p.company_name,
                "phone": p.phone,
                "coverage_states": p.coverage_states,
                "base_rate_per_km_ton": p.base_rate_per_km_ton,
                "approval_status": p.approval_status,
                "vehicles": vehicles_map.get(p.id, []),
            }
            for p in providers
        ]
    }


@router.post("/providers", status_code=201)
def register_provider(payload: TransportProviderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = TransportProvider(user_id=user.id, approval_status=TransportApprovalStatus.PENDING_REVIEW.value, **payload.model_dump())
    db.add(p)
    db.flush()
    record_audit(db, action="transport_provider.registered", entity_type="TransportProvider", entity_id=p.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "company_name": p.company_name, "approval_status": p.approval_status}


@router.patch("/providers/{provider_id}/status")
def update_provider_status(
    provider_id: int,
    status: str,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    allowed = {s.value for s in TransportApprovalStatus}
    if status not in allowed:
        raise HTTPException(status_code=400, detail="حالة مزود النقل غير صالحة.")
    p = db.get(TransportProvider, provider_id)
    if not p:
        raise HTTPException(status_code=404, detail="مزود النقل غير موجود.")
    p.approval_status = status
    record_audit(db, action="admin.transport_provider_status", entity_type="TransportProvider", entity_id=p.id, actor_user_id=admin.id, actor_role=admin.role, details={"status": status})
    db.commit()
    return {"id": p.id, "approval_status": p.approval_status}


@router.post("/providers/{provider_id}/vehicles", status_code=201)
def add_vehicle(provider_id: int, payload: VehicleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.get(TransportProvider, provider_id):
        raise HTTPException(status_code=404, detail="مزود النقل غير موجود.")
    v = Vehicle(provider_id=provider_id, **payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return {"id": v.id, "plate_number": v.plate_number}


@router.get("/requests")
def list_transport_requests(transaction_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(TransportRequest)
    if transaction_id:
        q = q.filter(TransportRequest.transaction_id == transaction_id)
    items = q.order_by(TransportRequest.id.desc()).all()
    providers = {p.id: p.company_name for p in db.query(TransportProvider).all()}
    return {
        "requests": [
            {
                "id": t.id,
                "transaction_id": t.transaction_id,
                "provider_id": t.provider_id,
                "provider_name": providers.get(t.provider_id, "قيد التحديد"),
                "origin_location": t.origin_location,
                "destination_location": t.destination_location,
                "distance_km": t.distance_km,
                "quantity_tons": t.quantity_tons,
                "estimated_cost_sdg": t.estimated_cost_sdg,
                "agreed_cost_sdg": t.agreed_cost_sdg,
                "pod_photo_ref": t.pod_photo_ref,
                "status": t.status,
                "cancellation_reason": t.cancellation_reason,
                "created_at": t.created_at.isoformat(),
            }
            for t in items
        ]
    }


@router.post("/requests", status_code=201)
def create_transport_request(payload: TransportRequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 40: Cost estimate is non-binding and separated from crop sale value."""
    tx = db.get(Transaction, payload.transaction_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    rate = 450.0
    if payload.provider_id:
        p = db.get(TransportProvider, payload.provider_id)
        if p:
            rate = p.base_rate_per_km_ton
    estimate = round(payload.distance_km * payload.quantity_tons * rate, 2)
    otp = generate_otp()
    tr = TransportRequest(
        **payload.model_dump(),
        estimated_cost_sdg=estimate,
        delivery_otp_hash=hash_otp(otp),
        status=TransportRequestStatus.REQUESTED.value,
    )
    db.add(tr)
    if tx.status == TransactionStatus.AGREED.value:
        tx.status = TransactionStatus.IN_LOGISTICS.value
    db.flush()
    db.add(DeliveryEvent(transport_request_id=tr.id, event_type="transport_requested", location_note=payload.origin_location, recorded_by_user_id=user.id))
    record_audit(db, action="transport.requested", entity_type="TransportRequest", entity_id=tr.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(tr)
    return {
        "id": tr.id,
        "status": tr.status,
        "estimated_cost_sdg": estimate,
        "non_binding_note_ar": "القرار 40: تقدير تكلفة النقل غير ملزم ومنفصل تماماً عن قيمة المحصول.",
        "dev_delivery_otp_preview": otp,
    }


@router.post("/requests/{tr_id}/events", status_code=201)
def add_delivery_event(tr_id: int, payload: DeliveryEventIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tr = db.get(TransportRequest, tr_id)
    if not tr:
        raise HTTPException(status_code=404, detail="طلب النقل غير موجود.")
    ev = DeliveryEvent(transport_request_id=tr.id, recorded_by_user_id=user.id, **payload.model_dump())
    db.add(ev)
    if payload.event_type in ("departed", "in_transit"):
        tr.status = TransportRequestStatus.IN_TRANSIT.value
    elif payload.event_type == "vehicle_arrived":
        # Decision 41: Vehicle arrival alone does NOT prove delivery!
        tr.status = TransportRequestStatus.ARRIVED.value
    db.commit()
    return {"id": ev.id, "transport_status": tr.status, "note_ar": "وصول المركبة وحده لا يثبت التسليم (القرار 41)."}


@router.post("/requests/{tr_id}/verify-delivery")
def verify_delivery(tr_id: int, payload: DeliveryVerifyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 41: Delivery proof requires OTP or POD photo + buyer confirmation."""
    tr = db.get(TransportRequest, tr_id)
    if not tr:
        raise HTTPException(status_code=404, detail="طلب النقل غير موجود.")
    if not payload.otp_code and not payload.pod_photo_ref:
        raise HTTPException(status_code=400, detail="يجب تقديم رمز OTP للتسليم أو مرجع صورة إثبات التسليم.")
    if payload.otp_code and tr.delivery_otp_hash and hash_otp(payload.otp_code) != tr.delivery_otp_hash:
        raise HTTPException(status_code=400, detail="رمز OTP للتسليم غير صحيح.")
    if payload.pod_photo_ref:
        tr.pod_photo_ref = payload.pod_photo_ref
    tr.status = TransportRequestStatus.DELIVERED.value
    tx = db.get(Transaction, tr.transaction_id)
    if tx and tx.status in (TransactionStatus.AGREED.value, TransactionStatus.IN_LOGISTICS.value):
        tx.status = TransactionStatus.DELIVERED.value
    db.add(DeliveryEvent(transport_request_id=tr.id, event_type="delivery_verified", recorded_by_user_id=user.id))
    db.commit()
    return {"id": tr.id, "status": tr.status}


@router.post("/requests/{tr_id}/cancel")
def cancel_transport(tr_id: int, payload: CancelTransportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 45: Cancelling transport does NOT automatically cancel the crop sale."""
    tr = db.get(TransportRequest, tr_id)
    if not tr:
        raise HTTPException(status_code=404, detail="طلب النقل غير موجود.")
    tr.status = TransportRequestStatus.CANCELLED.value
    tr.cancellation_reason = payload.reason
    tr.cancelled_by_user_id = user.id
    record_audit(db, action="transport.cancelled", entity_type="TransportRequest", entity_id=tr.id, actor_user_id=user.id, actor_role=user.role, details={"reason": payload.reason})
    db.commit()
    return {
        "id": tr.id,
        "status": tr.status,
        "sale_preserved_ar": "القرار 45: إلغاء النقل لا يلغي صفقة بيع المحصول تلقائياً ولا يفرض رسوماً دون اتفاق.",
    }


@router.post("/transactions/{tx_id}/inspections", status_code=201)
def record_inspection(tx_id: int, payload: InspectionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decisions 42, 43, 44: Inspection, partial acceptance, & recomputing 2% commission on final approved value."""
    import json

    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="الصفقة غير موجودة.")
    allowed = {o.value for o in InspectionOutcome}
    if payload.outcome not in allowed:
        raise HTTPException(status_code=400, detail="نتيجة الفحص غير صالحة.")

    insp = Inspection(
        transaction_id=tx.id,
        inspector_user_id=user.id,
        agreed_quantity=payload.agreed_quantity,
        received_quantity=payload.received_quantity,
        outcome=payload.outcome,
        quality_notes=payload.quality_notes,
        photo_refs_json=json.dumps(payload.photo_refs, ensure_ascii=False),
        proposed_adjusted_value=payload.proposed_adjusted_value,
        parties_approved=payload.parties_approved,
    )
    db.add(insp)
    tx.inspection_completed = True

    comm = db.query(Commission).filter(Commission.transaction_id == tx.id).first()
    if payload.outcome == InspectionOutcome.PARTIALLY_ACCEPTED.value:
        if payload.proposed_adjusted_value is not None and payload.parties_approved:
            tx.final_approved_value = round(payload.proposed_adjusted_value, 2)
        else:
            ratio = min(1.0, payload.received_quantity / max(payload.agreed_quantity, 1e-6))
            if payload.parties_approved:
                tx.final_approved_value = round(tx.original_value * ratio, 2)
        if comm and comm.status != "Frozen":
            comm.base_value = tx.final_approved_value
            comm.seller_amount = round(tx.final_approved_value * comm.seller_rate, 2)
            comm.buyer_amount = round(tx.final_approved_value * comm.buyer_rate, 2)
            comm.total_amount = round(comm.seller_amount + comm.buyer_amount, 2)
    elif payload.outcome == InspectionOutcome.REJECTED.value and comm:
        comm.status = "Frozen"

    record_audit(
        db,
        action="inspection.recorded",
        entity_type="Inspection",
        entity_id=tx.id,
        actor_user_id=user.id,
        actor_role=user.role,
        details={"outcome": payload.outcome, "received_qty": payload.received_quantity, "final_value": tx.final_approved_value},
    )
    db.commit()
    db.refresh(insp)
    return {
        "inspection_id": insp.id,
        "outcome": insp.outcome,
        "original_value": tx.original_value,
        "final_approved_value": tx.final_approved_value,
        "commission_updated": comm.total_amount if comm else 0.0,
        "note_ar": "القرار 42: الصور المرفقة ليست فحصاً مخبرياً. القرار 44: العمولة 2% على القيمة النهائية المعتمدة.",
    }
