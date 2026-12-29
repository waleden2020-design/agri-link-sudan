"""Offline-first Sync Queue router (Decisions 20, 21, 47).

Supports idempotent batch replay, conflict detection, and change logging.
NEVER allows client-side finalization of payments, disputes, commissions, or transaction closing.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.enums import SyncActionStatus
from backend.core.security import get_current_user
from backend.models.entities import Listing, Message, PurchaseRequest, SyncOperation, User
from backend.schemas.api_schemas import SyncBatchIn

router = APIRouter(prefix="/sync", tags=["Offline Sync"])

ALLOWED_SYNC_ENTITIES = {"listing", "purchase_request", "message"}


@router.post("/batch")
def process_sync_batch(payload: SyncBatchIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    results = []
    for item in payload.operations:
        existing_op = db.query(SyncOperation).filter(SyncOperation.client_mutation_id == item.client_mutation_id).first()
        if existing_op:
            results.append(
                {
                    "client_mutation_id": item.client_mutation_id,
                    "status": SyncActionStatus.DUPLICATE.value,
                    "server_entity_id": existing_op.server_entity_id,
                }
            )
            continue

        if item.entity_type not in ALLOWED_SYNC_ENTITIES:
            op = SyncOperation(
                user_id=user.id,
                client_mutation_id=item.client_mutation_id,
                entity_type=item.entity_type,
                operation=item.operation,
                status=SyncActionStatus.REJECTED.value,
                conflict_details_json=json.dumps(
                    {"reason": "server_authoritative_only", "message_ar": "القرار 21: العمليات المالية والنزاعات وإغلاق الصفقات تبقى خادمية."},
                    ensure_ascii=False,
                ),
            )
            db.add(op)
            results.append({"client_mutation_id": item.client_mutation_id, "status": SyncActionStatus.REJECTED.value, "reason": "server_authoritative_only"})
            continue

        server_id = None
        if item.entity_type == "listing":
            p = item.payload
            lst = Listing(
                client_mutation_id=item.client_mutation_id,
                seller_user_id=user.id,
                organization_id=user.organization_id,
                crop_id=int(p.get("crop_id", 1)),
                variety=p.get("variety"),
                grade=p.get("grade", "A"),
                quantity=float(p.get("quantity", 1)),
                unit=p.get("unit", "ton"),
                asking_price=float(p.get("asking_price", 1)),
                state_name=p.get("state_name", user.state_name or "القضارف"),
                available_from=p.get("available_from", "2026-12-30"),
                description=p.get("description"),
            )
            db.add(lst)
            db.flush()
            server_id = str(lst.id)
        elif item.entity_type == "purchase_request":
            p = item.payload
            req = PurchaseRequest(
                client_mutation_id=item.client_mutation_id,
                buyer_user_id=user.id,
                organization_id=user.organization_id,
                crop_id=int(p.get("crop_id", 1)),
                quantity=float(p.get("quantity", 1)),
                unit=p.get("unit", "ton"),
                target_price=float(p.get("target_price", 1)),
                state_name=p.get("state_name", user.state_name or "القضارف"),
                needed_by=p.get("needed_by", "2027-01-15"),
                notes=p.get("notes"),
            )
            db.add(req)
            db.flush()
            server_id = str(req.id)
        elif item.entity_type == "message":
            p = item.payload
            msg = Message(
                conversation_id=int(p["conversation_id"]),
                sender_user_id=user.id,
                client_mutation_id=item.client_mutation_id,
                body=str(p["body"]),
            )
            db.add(msg)
            db.flush()
            server_id = str(msg.id)

        db.add(
            SyncOperation(
                user_id=user.id,
                client_mutation_id=item.client_mutation_id,
                entity_type=item.entity_type,
                operation=item.operation,
                status=SyncActionStatus.APPLIED.value,
                server_entity_id=server_id,
            )
        )
        results.append({"client_mutation_id": item.client_mutation_id, "status": SyncActionStatus.APPLIED.value, "server_entity_id": server_id})

    db.commit()
    return {"processed": len(results), "results": results}


@router.get("/history")
def sync_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(SyncOperation).filter(SyncOperation.user_id == user.id).order_by(SyncOperation.id.desc()).limit(50).all()
    return {
        "operations": [
            {
                "client_mutation_id": r.client_mutation_id,
                "entity_type": r.entity_type,
                "operation": r.operation,
                "status": r.status,
                "server_entity_id": r.server_entity_id,
                "received_at": r.received_at.isoformat(),
            }
            for r in rows
        ]
    }
