"""Negotiation router: Conversations, Messages, Offers, Counter-Offers & Agreement creation (Decision 14)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.audit import notify_user, record_audit
from backend.core.config import settings
from backend.core.database import get_db
from backend.core.enums import OfferStatus, TransactionStatus, UserRole
from backend.core.security import get_current_user
from backend.models.entities import (
    Agreement,
    Commission,
    Conversation,
    Listing,
    Message,
    Offer,
    PurchaseRequest,
    Transaction,
    User,
)
from backend.schemas.api_schemas import ConversationIn, MessageIn, OfferIn

router = APIRouter(prefix="/negotiation", tags=["Negotiation & Agreements"])


def _ensure_participant(conv: Conversation, user: User):
    if user.role == UserRole.ADMIN.value:
        return
    if user.id not in {conv.seller_user_id, conv.buyer_user_id, conv.broker_user_id}:
        raise HTTPException(status_code=403, detail="غير مصرح لك بالوصول إلى هذه المحادثة.")


@router.get("/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Conversation)
    if user.role != UserRole.ADMIN.value:
        q = q.filter(
            (Conversation.seller_user_id == user.id)
            | (Conversation.buyer_user_id == user.id)
            | (Conversation.broker_user_id == user.id)
        )
    convs = q.order_by(Conversation.id.desc()).all()
    users = {u.id: u.full_name for u in db.query(User).all()}
    return {
        "conversations": [
            {
                "id": c.id,
                "listing_id": c.listing_id,
                "request_id": c.request_id,
                "seller_user_id": c.seller_user_id,
                "seller_name": users.get(c.seller_user_id, ""),
                "buyer_user_id": c.buyer_user_id,
                "buyer_name": users.get(c.buyer_user_id, ""),
                "broker_user_id": c.broker_user_id,
                "subject": c.subject,
                "status": c.status,
                "created_at": c.created_at.isoformat(),
            }
            for c in convs
        ]
    }


@router.post("/conversations", status_code=201)
def create_conversation(payload: ConversationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    seller_id = payload.seller_user_id
    buyer_id = payload.buyer_user_id
    if payload.listing_id and not seller_id:
        lst = db.get(Listing, payload.listing_id)
        if not lst:
            raise HTTPException(status_code=404, detail="العرض غير موجود.")
        seller_id = lst.seller_user_id
        buyer_id = buyer_id or user.id
    if payload.request_id and not buyer_id:
        req = db.get(PurchaseRequest, payload.request_id)
        if not req:
            raise HTTPException(status_code=404, detail="طلب الشراء غير موجود.")
        buyer_id = req.buyer_user_id
        seller_id = seller_id or user.id
    if not seller_id or not buyer_id:
        raise HTTPException(status_code=400, detail="يجب تحديد البائع والمشتري لبدء المحادثة.")

    conv = Conversation(
        listing_id=payload.listing_id,
        request_id=payload.request_id,
        seller_user_id=seller_id,
        buyer_user_id=buyer_id,
        broker_user_id=payload.broker_user_id or (user.id if user.role == UserRole.BROKER.value else None),
        subject=payload.subject,
    )
    db.add(conv)
    db.flush()
    record_audit(db, action="conversation.created", entity_type="Conversation", entity_id=conv.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "subject": conv.subject, "status": conv.status}


@router.get("/conversations/{conv_id}")
def get_conversation_detail(conv_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="المحادثة غير موجودة.")
    _ensure_participant(conv, user)
    users = {u.id: u.full_name for u in db.query(User).all()}
    msgs = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.id.asc()).all()
    offers = db.query(Offer).filter(Offer.conversation_id == conv.id).order_by(Offer.id.asc()).all()
    agreements = db.query(Agreement).filter(Agreement.conversation_id == conv.id).all()
    return {
        "conversation": {
            "id": conv.id,
            "listing_id": conv.listing_id,
            "request_id": conv.request_id,
            "seller_user_id": conv.seller_user_id,
            "seller_name": users.get(conv.seller_user_id, ""),
            "buyer_user_id": conv.buyer_user_id,
            "buyer_name": users.get(conv.buyer_user_id, ""),
            "subject": conv.subject,
            "status": conv.status,
        },
        "messages": [
            {
                "id": m.id,
                "sender_user_id": m.sender_user_id,
                "sender_name": users.get(m.sender_user_id, ""),
                "body": m.body,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
        "offers": [
            {
                "id": o.id,
                "sender_user_id": o.sender_user_id,
                "sender_name": users.get(o.sender_user_id, ""),
                "parent_offer_id": o.parent_offer_id,
                "quantity": o.quantity,
                "unit": o.unit,
                "unit_price": o.unit_price,
                "total_value": round(o.quantity * o.unit_price, 2),
                "currency": o.currency,
                "delivery_date": o.delivery_date,
                "delivery_location": o.delivery_location,
                "terms_notes": o.terms_notes,
                "status": o.status,
                "created_at": o.created_at.isoformat(),
            }
            for o in offers
        ],
        "agreements": [
            {
                "id": a.id,
                "accepted_offer_id": a.accepted_offer_id,
                "agreed_quantity": a.agreed_quantity,
                "unit": a.unit,
                "agreed_unit_price": a.agreed_unit_price,
                "agreed_total_value": a.agreed_total_value,
                "currency": a.currency,
                "delivery_date": a.delivery_date,
                "delivery_location": a.delivery_location,
                "status": a.status,
            }
            for a in agreements
        ],
    }


@router.post("/conversations/{conv_id}/messages", status_code=201)
def send_message(conv_id: int, payload: MessageIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="المحادثة غير موجودة.")
    _ensure_participant(conv, user)
    if payload.client_mutation_id:
        dup = db.query(Message).filter(Message.client_mutation_id == payload.client_mutation_id).first()
        if dup:
            return {"duplicate": True, "id": dup.id}
    m = Message(
        conversation_id=conv.id,
        sender_user_id=user.id,
        client_mutation_id=payload.client_mutation_id,
        body=payload.body,
    )
    db.add(m)
    other_id = conv.buyer_user_id if user.id == conv.seller_user_id else conv.seller_user_id
    notify_user(
        db,
        user_id=other_id,
        event_type="negotiation_message",
        title_ar="رسالة تفاوض جديدة",
        title_en="New negotiation message",
        body_ar=f"وصلتك رسالة جديدة في: {conv.subject}",
        body_en=f"You received a new message in: {conv.subject}",
    )
    db.commit()
    db.refresh(m)
    return {"duplicate": False, "id": m.id, "body": m.body}


@router.post("/conversations/{conv_id}/offers", status_code=201)
def submit_offer(conv_id: int, payload: OfferIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="المحادثة غير موجودة.")
    _ensure_participant(conv, user)
    if payload.parent_offer_id:
        parent = db.get(Offer, payload.parent_offer_id)
        if parent and parent.conversation_id == conv.id and parent.status == OfferStatus.PENDING.value:
            parent.status = OfferStatus.COUNTERED.value
    offer = Offer(
        conversation_id=conv.id,
        sender_user_id=user.id,
        parent_offer_id=payload.parent_offer_id,
        quantity=payload.quantity,
        unit=payload.unit,
        unit_price=payload.unit_price,
        currency=payload.currency,
        delivery_date=payload.delivery_date,
        delivery_location=payload.delivery_location,
        terms_notes=payload.terms_notes,
        status=OfferStatus.PENDING.value,
    )
    db.add(offer)
    db.flush()
    record_audit(db, action="offer.submitted", entity_type="Offer", entity_id=offer.id, actor_user_id=user.id, actor_role=user.role)
    db.commit()
    db.refresh(offer)
    return {"id": offer.id, "status": offer.status, "total_value": round(offer.quantity * offer.unit_price, 2)}


@router.post("/offers/{offer_id}/accept")
def accept_offer(offer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Decision 14: Accepting an offer creates an Agreement + Transaction + initial Commission estimate."""
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="العرض غير موجود.")
    conv = db.get(Conversation, offer.conversation_id)
    _ensure_participant(conv, user)
    if offer.sender_user_id == user.id and user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=400, detail="لا يمكن لمقدم العرض قبول عرضه بنفسه؛ يجب قبول الطرف المقابل.")
    if offer.status != OfferStatus.PENDING.value:
        raise HTTPException(status_code=400, detail=f"لا يمكن قبول العرض في حالته الحالية: {offer.status}")

    offer.status = OfferStatus.ACCEPTED.value
    total_val = round(offer.quantity * offer.unit_price, 2)
    crop_id = None
    if conv.listing_id:
        lst = db.get(Listing, conv.listing_id)
        crop_id = lst.crop_id if lst else None
    elif conv.request_id:
        req = db.get(PurchaseRequest, conv.request_id)
        crop_id = req.crop_id if req else None

    agreement = Agreement(
        conversation_id=conv.id,
        accepted_offer_id=offer.id,
        seller_user_id=conv.seller_user_id,
        buyer_user_id=conv.buyer_user_id,
        crop_id=crop_id,
        agreed_quantity=offer.quantity,
        unit=offer.unit,
        agreed_unit_price=offer.unit_price,
        agreed_total_value=total_val,
        currency=offer.currency,
        delivery_date=offer.delivery_date,
        delivery_location=offer.delivery_location,
        terms_json=json.dumps({"notes": offer.terms_notes or ""}, ensure_ascii=False),
    )
    db.add(agreement)
    db.flush()

    tx = Transaction(
        agreement_id=agreement.id,
        seller_user_id=conv.seller_user_id,
        buyer_user_id=conv.buyer_user_id,
        broker_user_id=conv.broker_user_id,
        original_value=total_val,
        final_approved_value=total_val,
        currency=offer.currency,
        status=TransactionStatus.AGREED.value,
    )
    db.add(tx)
    db.flush()

    seller_fee = round(total_val * settings.seller_commission_rate, 2)
    buyer_fee = round(total_val * settings.buyer_commission_rate, 2)
    commission = Commission(
        transaction_id=tx.id,
        base_value=total_val,
        seller_rate=settings.seller_commission_rate,
        buyer_rate=settings.buyer_commission_rate,
        seller_amount=seller_fee,
        buyer_amount=buyer_fee,
        total_amount=round(seller_fee + buyer_fee, 2),
        currency=offer.currency,
        status="Accrued",
    )
    db.add(commission)
    conv.status = "Agreed"

    for uid in (conv.seller_user_id, conv.buyer_user_id):
        notify_user(
            db,
            user_id=uid,
            event_type="agreement_created",
            title_ar="تم إنشاء اتفاقية وصفقة جديدة",
            title_en="Agreement & transaction created",
            body_ar=f"تم اعتماد عرض بقيمة {total_val:,.0f} {offer.currency} وفتح الصفقة #{tx.id}.",
            body_en=f"Offer accepted for {total_val:,.0f} {offer.currency}. Transaction #{tx.id} opened.",
            dedup_key=f"tx-created-{tx.id}-{uid}",
        )
    record_audit(
        db,
        action="offer.accepted_agreement_created",
        entity_type="Transaction",
        entity_id=tx.id,
        actor_user_id=user.id,
        actor_role=user.role,
        details={"agreement_id": agreement.id, "total_value": total_val},
    )
    db.commit()
    return {
        "offer_status": offer.status,
        "agreement_id": agreement.id,
        "transaction_id": tx.id,
        "agreed_total_value": total_val,
        "commission_preview": {
            "seller_1pct": seller_fee,
            "buyer_1pct": buyer_fee,
            "total_2pct": round(seller_fee + buyer_fee, 2),
            "note_ar": "العمولة لا تُستحق إلا بعد اكتمال الصفقة وتتوقف أثناء النزاع.",
        },
    }


@router.post("/offers/{offer_id}/reject")
def reject_offer(offer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    offer = db.get(Offer, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="العرض غير موجود.")
    conv = db.get(Conversation, offer.conversation_id)
    _ensure_participant(conv, user)
    offer.status = OfferStatus.REJECTED.value
    db.commit()
    return {"id": offer.id, "status": offer.status}
