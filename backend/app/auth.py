import hashlib
import os
import secrets
from datetime import datetime, timedelta
import jwt
from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from .database import get_db
from .models import User

SECRET_KEY = os.environ.get("RELIEFLINK_SECRET_KEY") or secrets.token_urlsafe(48)
ALGORITHM = "HS256"

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000)
    return f"{salt}${dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000)
        return secrets.compare_digest(dk.hex(), digest)
    except Exception:
        return False

def make_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "exp": datetime.utcnow() + timedelta(days=7),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def user_to_dict(u: User):
    badges = [r.code for r in getattr(u, "_badges", [])]
    return {
        "id": u.id,
        "name": u.name,
        "account": u.account,
        "phone": u.phone,
        "avatar": u.avatar if str(u.avatar or "").startswith(("http://", "https://", "/", "data:")) else "",
        "roles": u.roles or ["donor"],
        "org_id": u.org_id,
        "org_name": u.org_name or "",
        "verified": bool(u.verified),
        "locality_region": u.locality_region or "",
        "credit_score": u.credit_score if u.credit_score is not None else 100,
        "points": u.points or 0,
        "volunteer_hours": u.volunteer_hours or 0,
        "badges": badges,
    }

def get_current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="请先登录")
    token = authorization[7:]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user = db.get(User, int(payload["sub"]))
    except Exception:
        user = None
    if not user:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")
    return user

def get_optional_user(authorization: str = Header(default=""), db: Session = Depends(get_db)):
    if not authorization.startswith("Bearer "):
        return None
    try:
        payload = jwt.decode(authorization[7:], SECRET_KEY, algorithms=[ALGORITHM])
        return db.get(User, int(payload["sub"]))
    except Exception:
        return None

def has_role(user: User, *roles: str) -> bool:
    if not user:
        return False
    user_roles = set(user.roles or [])
    return "admin" in user_roles or bool(user_roles.intersection(set(roles)))

def require_roles(user: User, *roles: str):
    if not has_role(user, *roles):
        raise HTTPException(status_code=403, detail="当前角色无权执行此操作（志愿者协助草稿需由指定责任人确认）")

def is_volunteer_only(user: User) -> bool:
    roles = set(user.roles or [])
    return roles == {"volunteer"}

def _to_safe_text(v, default: str = "") -> str:
    if v is None:
        return default
    return v if isinstance(v, str) else str(v)

def add_audit(db: Session, user: User, action: str, resource: str, detail: str = ""):
    from .models import AuditLog
    db.add(AuditLog(
        user_name=_to_safe_text(user.name if user else None, "系统") or "系统",
        action=_to_safe_text(action),
        resource=_to_safe_text(resource),
        detail=_to_safe_text(detail)[:480],
    ))

def notify(db: Session, user_id, title: str, content: str, ntype: str = "INFO"):
    from .models import Notification
    db.add(Notification(user_id=user_id, title=_to_safe_text(title), content=_to_safe_text(content), type=ntype if isinstance(ntype, str) else "INFO"))
