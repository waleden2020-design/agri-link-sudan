"""Audit logging and idempotency utilities (Decisions 5, 20, 25, 32, 35)."""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[str | int] = None,
    actor_user_id: Optional[int] = None,
    actor_role: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    classification: str = "Internal",
    ip_address: Optional[str] = None,
):
    from backend.models.entities import AuditLog

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details_json=json.dumps(details or {}, ensure_ascii=False),
        data_classification=classification,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def notify_user(
    db: Session,
    *,
    user_id: int,
    event_type: str,
    title_ar: str,
    title_en: str,
    body_ar: str,
    body_en: str,
    dedup_key: Optional[str] = None,
    channel: str = "in_app",
):
    """Create notification with deduplication (Decision 15)."""
    from backend.models.entities import Notification

    if dedup_key:
        existing = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.dedup_key == dedup_key)
            .first()
        )
        if existing:
            return existing

    note = Notification(
        user_id=user_id,
        event_type=event_type,
        title_ar=title_ar,
        title_en=title_en,
        body_ar=body_ar,
        body_en=body_en,
        channel=channel,
        dedup_key=dedup_key,
    )
    db.add(note)
    return note
