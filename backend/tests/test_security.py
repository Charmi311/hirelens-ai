import pytest
from fastapi import HTTPException

from app.api.deps import require_role
from app.core.config import Settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.integrations.base import should_use_live_mode
from app.ml.registry import LazyModelRegistry
from app.models.user import User


def test_argon2_password_hashing_and_verification() -> None:
    hashed = hash_password("StrongPass@2026")
    assert hashed.startswith("$argon2")
    assert verify_password("StrongPass@2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_access_and_refresh_token_types() -> None:
    access_token, access_jti = create_access_token(subject="user-123", role="student")
    refresh_token, refresh_jti, _ = create_refresh_token(subject="user-123")

    access_payload = decode_token(access_token, expected_type="access")
    assert access_payload["sub"] == "user-123"
    assert access_payload["jti"] == access_jti
    assert access_payload["role"] == "student"

    refresh_payload = decode_token(refresh_token, expected_type="refresh")
    assert refresh_payload["sub"] == "user-123"
    assert refresh_payload["jti"] == refresh_jti

    with pytest.raises(TokenError):
        decode_token(access_token, expected_type="refresh")

    with pytest.raises(TokenError):
        decode_token(refresh_token, expected_type="access")


def test_lazy_model_registry_caches_single_load() -> None:
    registry = LazyModelRegistry()
    load_count = 0

    def loader() -> dict[str, str]:
        nonlocal load_count
        load_count += 1
        return {"model": "loaded"}

    assert registry.is_loaded("embedder") is False
    first = registry.get_or_load("embedder", loader)
    second = registry.get_or_load("embedder", loader)
    assert first is second
    assert load_count == 1
    assert registry.is_loaded("embedder") is True


def test_production_settings_reject_placeholder_secrets() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(APP_ENV="production", JWT_SECRET_KEY="dev-only-short")


def test_external_mode_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXTERNAL_MODE", "demo")
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert should_use_live_mode(True) is False
    monkeypatch.setenv("EXTERNAL_MODE", "auto")
    get_settings.cache_clear()
    assert should_use_live_mode(True) is True
    assert should_use_live_mode(False) is False
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_require_role_guard_blocks_unauthorized_role() -> None:
    guard = require_role("admin")
    student = User(email="a@b.com", password_hash="x", role="student", is_active=True)
    admin = User(email="admin@b.com", password_hash="x", role="admin", is_active=True)

    with pytest.raises(HTTPException) as exc_info:
        await guard(student)
    assert exc_info.value.status_code == 403

    allowed = await guard(admin)
    assert allowed.role == "admin"
