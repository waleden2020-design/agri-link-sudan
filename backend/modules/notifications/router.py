"""Notifications router (Decision 15)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import get_current_user
from backend.models.entities import Notification, User

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(50).all()
    return {
        "unread_count": sum(1 for r in rows if not r.is_read),
        "notifications": [
            {
                "id": r.id,
                "event_type": r.event_type,
                "title_ar": r.title_ar,
                "title_en": r.title_en,
                "body_ar": r.body_ar,
                "body_en": r.body_en,
                "channel": r.channel,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.patch("/{note_id}/read")
def mark_read(note_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = db.get(Notification, note_id)
    if not note or note.user_id != user.id:
        raise HTTPException(status_code=404, detail="الإشعار غير موجود.")
    note.is_read = True
    db.commit()
    return {"id": note.id, "is_read": True}
