import uuid
from datetime import UTC, datetime

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import RefreshToken, User, UserProfile
from app.schemas.auth import (
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenPairResponse,
    UserOut,
)


async def _issue_token_pair(db: AsyncSession, user: User) -> TokenPairResponse:
    """Create access + refresh tokens and persist hashed refresh session in PostgreSQL."""
    settings = get_settings()
    access_token, access_jti = create_access_token(subject=str(user.id), role=user.role)
    refresh_token, refresh_jti, expires_at = create_refresh_token(subject=str(user.id))

    token_record = RefreshToken(
        user_id=user.id,
        jti=refresh_jti,
        access_jti=access_jti,
        token_hash=hash_token(refresh_token),
        expires_at=expires_at,
    )
    db.add(token_record)
    await db.commit()

    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


async def register_user(db: AsyncSession, payload: RegisterRequest) -> TokenPairResponse:
    """Register a new student user with Argon2 password hashing and initial profile."""
    normalized_email = payload.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise AppError(
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_exists",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="student",
        is_active=True,
    )
    profile = UserProfile(
        user=user,
        full_name=payload.full_name.strip(),
        university=payload.university.strip() if payload.university else None,
        degree=payload.degree.strip() if payload.degree else None,
        graduation_year=payload.graduation_year,
        target_role=payload.target_role.strip() if payload.target_role else None,
    )
    db.add(user)
    db.add(profile)
    await db.flush()

    created_user = await db.scalar(
        select(User).options(selectinload(User.profile)).where(User.id == user.id)
    )
    assert created_user is not None
    return await _issue_token_pair(db, created_user)


async def authenticate_user(db: AsyncSession, payload: LoginRequest) -> TokenPairResponse:
    """Verify credentials using Argon2 and issue JWT access + refresh tokens."""
    normalized_email = payload.email.strip().lower()
    user = await db.scalar(
        select(User).options(selectinload(User.profile)).where(User.email == normalized_email)
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
        )
    if not user.is_active:
        raise AppError(
            message="Account is deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="inactive_account",
        )
    return await _issue_token_pair(db, user)


async def rotate_refresh_token(db: AsyncSession, raw_refresh_token: str) -> TokenPairResponse:
    """Validate and rotate a refresh token; revoke all sessions if reuse is detected."""
    try:
        payload = decode_token(raw_refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise AppError(
            str(exc),
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_refresh_token",
        ) from exc

    user_id = uuid.UUID(payload["sub"])
    jti = payload["jti"]
    record = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))

    if not record or record.token_hash != hash_token(raw_refresh_token):
        raise AppError(
            "Refresh token is invalid.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_refresh_token",
        )

    now = datetime.now(UTC)
    if record.revoked_at is not None:
        # Refresh token reuse detected: revoke every active session for this user.
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        raise AppError(
            "Refresh token has already been revoked. Please sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="refresh_token_reused",
        )

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        record.revoked_at = now
        await db.commit()
        raise AppError(
            "Refresh token has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="refresh_token_expired",
        )

    user = await db.scalar(
        select(User).options(selectinload(User.profile)).where(User.id == user_id)
    )
    if not user or not user.is_active:
        raise AppError(
            "User account unavailable.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_user",
        )

    record.revoked_at = now
    await db.flush()
    return await _issue_token_pair(db, user)


async def revoke_session(
    db: AsyncSession,
    access_jti: str,
    user_id: uuid.UUID,
    raw_refresh_token: str | None = None,
) -> None:
    """Revoke the active session matching the refresh token or current access token."""
    now = datetime.now(UTC)
    if raw_refresh_token:
        try:
            payload = decode_token(raw_refresh_token, expected_type="refresh")
            refresh_jti = payload["jti"]
            await db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.jti == refresh_jti,
                    RefreshToken.user_id == user_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
        except TokenError:
            pass

    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.access_jti == access_jti,
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await db.commit()


async def update_user_profile(
    db: AsyncSession,
    user: User,
    payload: ProfileUpdateRequest,
) -> User:
    """Update editable fields on the authenticated user's profile."""
    profile = user.profile
    if not profile:
        profile = UserProfile(user_id=user.id, full_name="Student")
        db.add(profile)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value.strip() if isinstance(value, str) else value)

    await db.commit()
    refreshed = await db.scalar(
        select(User).options(selectinload(User.profile)).where(User.id == user.id)
    )
    assert refreshed is not None
    return refreshed
