import os
import secrets
import bcrypt
from fastapi import Request
from .db import SessionLocal
from .models import User

SESSION_SECRET = os.getenv("ISPBOX_SESSION_SECRET", "dev-secret-change-me")

def hash_password(password: str) -> str:
    pw = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw, salt).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

def new_session_token() -> str:
    return secrets.token_urlsafe(32)

def get_current_user(request: Request):
    token = request.cookies.get("redrockbox_session")
    if not token:
        return None
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.session_token == token, User.is_active == True).first()
        if not u:
            return None
        return {
            "id": u.id,
            "email": u.email,
            "role": u.role,
            "tenant_id": u.tenant_id,
        }
    finally:
        db.close()

def require_owner(user):
    return user and user.get("role") == "owner"
