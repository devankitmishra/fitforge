import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflict, Unauthorized
from app.core.security import (
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.domains.auth.models import RefreshToken, User


async def register(db: AsyncSession, name: str, email: str, password: str) -> User:
    email = email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("An account with this email already exists")
    user = User(name=name.strip(), email=email, password_hash=hash_password(password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email.lower()))
    # Same error for unknown email and wrong password (no account enumeration).
    if not user or not verify_password(password, user.password_hash) or not user.is_active:
        raise Unauthorized("Incorrect email or password")
    return user


async def issue_refresh_token(db: AsyncSession, user_id: int, family_id: str | None = None) -> str:
    raw, hashed = new_refresh_token()
    now = datetime.now(UTC)
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hashed,
            family_id=family_id or secrets.token_hex(16),
            expires_at=now + timedelta(days=get_settings().refresh_token_days),
            created_at=now,
        )
    )
    await db.commit()
    return raw


async def rotate_refresh_token(db: AsyncSession, raw: str) -> tuple[User, str]:
    now = datetime.now(UTC)
    token = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw)))
    if token is None:
        raise Unauthorized("Session expired, please log in again")
    if token.revoked_at is not None:
        # Reuse of a rotated token => likely stolen. Kill the whole family.
        await db.execute(
            update(RefreshToken).where(RefreshToken.family_id == token.family_id).values(revoked_at=now)
        )
        await db.commit()
        raise Unauthorized("Session invalidated, please log in again")
    if token.expires_at < now:
        raise Unauthorized("Session expired, please log in again")
    token.revoked_at = now
    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise Unauthorized()
    new_raw = await issue_refresh_token(db, user.id, token.family_id)
    return user, new_raw


async def revoke_refresh_token(db: AsyncSession, raw: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw), RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()
