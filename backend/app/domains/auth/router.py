from fastapi import APIRouter, Request, Response

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser
from app.core.errors import Unauthorized
from app.core.security import create_access_token
from app.domains.auth import service
from app.domains.auth.schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE = "ff_refresh"


def _set_cookie(response: Response, raw: str) -> None:
    s = get_settings()
    response.set_cookie(
        COOKIE,
        raw,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        max_age=s.refresh_token_days * 86400,
        path="/api/auth",
    )


@router.post("/register", response_model=TokenOut, status_code=201)
async def register(body: RegisterIn, response: Response, db: DB):
    user = await service.register(db, body.name, body.email, body.password)
    _set_cookie(response, await service.issue_refresh_token(db, user.id))
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, response: Response, db: DB):
    user = await service.authenticate(db, body.email, body.password)
    _set_cookie(response, await service.issue_refresh_token(db, user.id))
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenOut)
async def refresh(request: Request, response: Response, db: DB):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise Unauthorized("No session")
    user, new_raw = await service.rotate_refresh_token(db, raw)
    _set_cookie(response, new_raw)
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: DB):
    raw = request.cookies.get(COOKIE)
    if raw:
        await service.revoke_refresh_token(db, raw)
    response.delete_cookie(COOKIE, path="/api/auth")


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user
