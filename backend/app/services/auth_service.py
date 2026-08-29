from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.exceptions import AppException, ConflictError
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.services.user_service import get_user_by_email


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def register_user(db: Session, email: str, password: str, full_name: str | None) -> User:
    if get_user_by_email(db, email):
        raise ConflictError("An account with this email already exists")
    user = User(email=email, hashed_password=hash_password(password), full_name=full_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        raise AppException("Invalid email or password", "INVALID_CREDENTIALS", 401)
    return user


def issue_tokens(db: Session, user: User) -> tuple[str, str]:
    access = create_access_token({"sub": str(user.id)})
    refresh = create_refresh_token({"sub": str(user.id)})
    expires_at = _utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.add(RefreshToken(user_id=user.id, token=refresh, expires_at=expires_at))
    db.commit()
    return access, refresh


def rotate_refresh_token(db: Session, refresh_token: str) -> tuple[str, str]:
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise AppException("Invalid refresh token", "INVALID_TOKEN", 401)

    stored = db.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    if not stored or stored.expires_at < _utcnow():
        raise AppException("Refresh token expired or revoked", "INVALID_TOKEN", 401)

    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user or not user.is_active:
        raise AppException("User not found", "INVALID_TOKEN", 401)

    db.delete(stored)
    db.commit()
    return issue_tokens(db, user)
