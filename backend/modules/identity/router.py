"""Identity, Auth, OTP Verification, Consent & Data Rights router (Decisions 6, 7, 32, 33, 51, 52)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.audit import record_audit
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.enums import UserRole, VerificationStatus
from backend.core.security import (
    create_access_token,
    generate_otp,
    get_current_user,
    hash_otp,
    hash_password,
    require_roles,
    verify_password,
)
from backend.models.entities import Consent, DataRequest, User
from backend.schemas.api_schemas import (
    ConsentIn,
    DataRequestIn,
    LoginIn,
    OTPVerifyIn,
    RegisterIn,
    VerificationReviewIn,
)

router = APIRouter(prefix="/identity", tags=["Identity & Governance"])

ALLOWED_SELF_ROLES = {
    UserRole.FARMER.value,
    UserRole.TRADER.value,
    UserRole.BUYER.value,
    UserRole.BROKER.value,
    UserRole.AGRICULTURAL_ORGANIZATION.value,
    UserRole.TRANSPORT_PROVIDER.value,
}


def _serialize_user(u: User) -> dict:
    return {
        "id": u.id,
        "full_name": u.full_name,
        "phone": u.phone,
        "email": u.email,
        "role": u.role,
        "organization_id": u.organization_id,
        "state_name": u.state_name,
        "locality_name": u.locality_name,
        "preferred_lang": u.preferred_lang,
        "verification_status": u.verification_status,
        "phone_verified": u.phone_verified,
        "created_at": u.created_at.isoformat(),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if payload.role not in ALLOWED_SELF_ROLES:
        raise HTTPException(status_code=400, detail="نوع الحساب غير مسموح به للتسجيل الذاتي.")
    if db.query(User).filter(User.phone == payload.phone).first():
        raise HTTPException(status_code=409, detail="رقم الهاتف مسجل مسبقاً.")
    if payload.email and db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="البريد الإلكتروني مسجل مسبقاً.")

    otp = generate_otp()
    user = User(
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        organization_id=payload.organization_id,
        state_name=payload.state_name,
        locality_name=payload.locality_name,
        preferred_lang=payload.preferred_lang,
        verification_status=VerificationStatus.UNVERIFIED.value,
        otp_hash=hash_otp(otp),
        otp_expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.otp_ttl_seconds),
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        action="user.register",
        entity_type="User",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        classification="Confidential",
    )
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role, user.organization_id)
    resp = {"user": _serialize_user(user), "access_token": token, "token_type": "bearer"}
    if settings.environment == "development":
        resp["dev_otp_preview"] = otp  # Never returned in production
    return resp


@router.post("/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.phone == payload.phone).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="رقم الهاتف أو كلمة المرور غير صحيحة.")
    token = create_access_token(user.id, user.role, user.organization_id)
    return {"user": _serialize_user(user), "access_token": token, "token_type": "bearer"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@router.post("/otp/verify")
def verify_phone_otp(payload: OTPVerifyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.otp_hash or not user.otp_expires_at:
        raise HTTPException(status_code=400, detail="لا يوجد رمز OTP نشط.")
    now = datetime.now(timezone.utc)
    exp = user.otp_expires_at if user.otp_expires_at.tzinfo else user.otp_expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=400, detail="انتهت صلاحية رمز التحقق.")
    if user.otp_hash != hash_otp(payload.otp_code):
        raise HTTPException(status_code=400, detail="رمز التحقق غير صحيح.")
    user.phone_verified = True
    if user.verification_status == VerificationStatus.UNVERIFIED.value:
        user.verification_status = VerificationStatus.PHONE_VERIFIED.value
    user.otp_hash = None
    record_audit(db, action="user.phone_verified", entity_type="User", entity_id=user.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    return {"user": _serialize_user(user)}


@router.post("/verification/submit-document")
def submit_id_doc(doc_ref: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.id_document_ref = doc_ref
    user.verification_status = VerificationStatus.PENDING_REVIEW.value
    record_audit(db, action="user.id_doc_submitted", entity_type="User", entity_id=user.id, actor_user_id=user.id, actor_role=user.role, classification="Restricted")
    db.commit()
    return {"user": _serialize_user(user)}


@router.patch("/users/{user_id}/verification")
def review_verification(
    user_id: int,
    payload: VerificationReviewIn,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    allowed = {s.value for s in VerificationStatus}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="حالة تحقق غير صالحة.")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود.")
    target.verification_status = payload.status
    target.verification_notes = payload.notes
    record_audit(
        db,
        action="admin.verification_review",
        entity_type="User",
        entity_id=target.id,
        actor_user_id=admin.id,
        actor_role=admin.role,
        details={"new_status": payload.status},
        classification="Restricted",
    )
    db.commit()
    return {"user": _serialize_user(target)}


@router.get("/users")
def list_users(admin: User = Depends(require_roles(UserRole.ADMIN)), db: Session = Depends(get_db)):
    return {"users": [_serialize_user(u) for u in db.query(User).order_by(User.id.asc()).all()]}


@router.post("/consents")
def set_consent(payload: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    c = Consent(
        user_id=user.id,
        organization_id=user.organization_id,
        purpose=payload.purpose,
        policy_version=payload.policy_version,
        granted=payload.granted,
        granted_at=now if payload.granted else None,
        withdrawn_at=None if payload.granted else now,
        notes=payload.notes,
    )
    db.add(c)
    record_audit(db, action="consent.updated", entity_type="Consent", actor_user_id=user.id, actor_role=user.role, details={"purpose": payload.purpose, "granted": payload.granted})
    db.commit()
    db.refresh(c)
    return {"id": c.id, "purpose": c.purpose, "granted": c.granted, "policy_version": c.policy_version}


@router.get("/consents")
def list_consents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Consent).filter(Consent.user_id == user.id).order_by(Consent.id.desc()).all()
    return {
        "consents": [
            {
                "id": r.id,
                "purpose": r.purpose,
                "policy_version": r.policy_version,
                "granted": r.granted,
                "granted_at": r.granted_at.isoformat() if r.granted_at else None,
                "withdrawn_at": r.withdrawn_at.isoformat() if r.withdrawn_at else None,
            }
            for r in rows
        ]
    }


@router.post("/data-requests", status_code=201)
def create_data_request(payload: DataRequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    req = DataRequest(user_id=user.id, request_type=payload.request_type, details=payload.details)
    db.add(req)
    record_audit(db, action="privacy.data_request", entity_type="DataRequest", actor_user_id=user.id, actor_role=user.role, details={"type": payload.request_type})
    db.commit()
    db.refresh(req)
    return {"id": req.id, "request_type": req.request_type, "status": req.status}


@router.get("/export-my-data")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 52: Data portability export for the authenticated user."""
    from backend.models.entities import Farm, Listing, PurchaseRequest

    return {
        "profile": _serialize_user(user),
        "farms": [{"id": f.id, "name": f.name, "state": f.state_name} for f in db.query(Farm).filter(Farm.owner_user_id == user.id).all()],
        "listings": [{"id": l.id, "crop_id": l.crop_id, "qty": l.quantity, "unit": l.unit, "price": l.asking_price} for l in db.query(Listing).filter(Listing.seller_user_id == user.id).all()],
        "purchase_requests": [{"id": r.id, "crop_id": r.crop_id, "qty": r.quantity, "unit": r.unit, "target_price": r.target_price} for r in db.query(PurchaseRequest).filter(PurchaseRequest.buyer_user_id == user.id).all()],
    }
