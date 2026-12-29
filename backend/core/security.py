"""Authentication, scrypt password hashing, signed tokens, OTP, and RBAC+ABAC helpers (Decisions 25, 32, 33)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Iterable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.enums import UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password using stdlib scrypt (zero native wheel dependency)."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt_hex),
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_hex, expected_hex = stored_hash.split("$")
        if algo != "scrypt":
            return False
        candidate = hash_password(password, salt=salt_hex).split("$")[2]
        return hmac.compare_digest(candidate, expected_hex)
    except Exception:
        return False


def hash_otp(code: str) -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        code.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_otp() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(user_id: int, role: str, org_id: Optional[int] = None) -> str:
    """Create a signed HMAC-SHA256 JWT-compatible token."""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "role": role,
        "org_id": org_id,
        "iat": now,
        "exp": now + settings.token_ttl_seconds,
    }
    h_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url(sig)}"


def decode_access_token(token: str) -> dict:
    try:
        h_b64, p_b64, s_b64 = token.split(".")
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url(expected), s_b64):
            raise ValueError("Invalid signature")
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="رمز المصادقة غير صالح أو منتهي الصلاحية / Invalid or expired token.",
        ) from exc


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    from backend.models.entities import User

    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="يرجى تسجيل الدخول أولاً / Authentication required.",
        )
    payload = decode_access_token(credentials.credentials)
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="الحساب غير نشط أو غير موجود / Account inactive or not found.",
        )
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    from backend.models.entities import User

    if not credentials or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        return db.get(User, int(payload["sub"]))
    except HTTPException:
        return None


def require_roles(*allowed_roles: UserRole | str):
    allowed = {r.value if isinstance(r, UserRole) else r for r in allowed_roles}

    def _checker(user=Depends(get_current_user)):
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="لا تملك الصلاحية لتنفيذ هذا الإجراء / Insufficient role permissions.",
            )
        return user

    return _checker


def check_abac_access(
    user,
    owner_user_id: Optional[int] = None,
    resource_org_id: Optional[int] = None,
    allow_roles: Iterable[str] = (UserRole.ADMIN.value,),
) -> bool:
    """Attribute-based access check (user, action, data, organization, context — Decision 32)."""
    if user.role in allow_roles:
        return True
    if owner_user_id is not None and user.id == owner_user_id:
        return True
    if (
        user.role == UserRole.AGRICULTURAL_ORGANIZATION.value
        and user.organization_id is not None
        and resource_org_id is not None
        and user.organization_id == resource_org_id
    ):
        return True
    return False
