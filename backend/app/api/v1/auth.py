from fastapi import APIRouter, Depends, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_auth_context, get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPairResponse,
    UserOut,
)
from app.services.auth_service import (
    authenticate_user,
    register_user,
    revoke_session,
    rotate_refresh_token,
    update_user_profile,
)

router = APIRouter(prefix="/auth", tags=["Authentication & Profile"])
limiter = Limiter(key_func=get_remote_address)


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def register(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    return await register_user(db, payload)


@router.post("/login", response_model=TokenPairResponse)
@limiter.limit("15/minute")
async def login(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    return await authenticate_user(db, payload)


@router.post("/refresh", response_model=TokenPairResponse)
@limiter.limit("20/minute")
async def refresh(
    request: Request,
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenPairResponse:
    return await rotate_refresh_token(db, payload.refresh_token)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    raw_refresh = payload.refresh_token if payload else None
    await revoke_session(
        db=db,
        access_jti=auth.access_jti,
        user_id=auth.user.id,
        raw_refresh_token=raw_refresh,
    )
    return MessageResponse(message="Signed out and session revoked successfully.")


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    updated = await update_user_profile(db, current_user, payload)
    return UserOut.model_validate(updated)
