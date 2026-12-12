import pytest

from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.ml.registry import LazyModelRegistry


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
