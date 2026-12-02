from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.errors import AppError, Unauthorized
from app.core.security import decode_access_token
from app.domains.auth.models import User

DB = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(request: Request, db: DB) -> User:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise Unauthorized()
    user_id = decode_access_token(header.split(" ", 1)[1])
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise Unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_onboarded_user(user: CurrentUser) -> User:
    if not user.onboarding_complete:
        raise AppError("Complete onboarding first", "onboarding_required", 403)
    return user


OnboardedUser = Annotated[User, Depends(get_onboarded_user)]
