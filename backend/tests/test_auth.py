import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_login_profile_and_duplicate_email(client: AsyncClient) -> None:
    register_payload = {
        "email": "Charmi@dau.ac.in",
        "password": "SecurePassword123!",
        "full_name": "Charmi Kumbhani",
        "university": "Dhirubhai Ambani University",
        "degree": "MScIT",
        "graduation_year": 2027,
        "target_role": "AI/ML Engineer",
    }
    res = await client.post("/api/v1/auth/register", json=register_payload)
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "charmi@dau.ac.in"
    assert body["user"]["profile"]["full_name"] == "Charmi Kumbhani"

    # Duplicate registration must return 409
    dup = await client.post("/api/v1/auth/register", json=register_payload)
    assert dup.status_code == 409

    # Wrong password must return 401
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "charmi@dau.ac.in", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login + /me + profile update
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "charmi@dau.ac.in", "password": "SecurePassword123!"},
    )
    assert login_res.status_code == 200
    access_token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["profile"]["degree"] == "MScIT"

    update_res = await client.put(
        "/api/v1/auth/profile",
        headers=headers,
        json={"target_role": "Backend SDE", "bio": "Preparing for 2027 placements."},
    )
    assert update_res.status_code == 200
    assert update_res.json()["profile"]["target_role"] == "Backend SDE"


@pytest.mark.asyncio
async def test_refresh_rotation_reuse_detection_and_logout_revocation(client: AsyncClient) -> None:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "student2@dau.ac.in",
            "password": "Password@2026",
            "full_name": "Student Two",
        },
    )
    assert res.status_code == 201
    tokens_1 = res.json()

    # Rotate refresh token
    refresh_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens_1["refresh_token"]},
    )
    assert refresh_res.status_code == 200
    tokens_2 = refresh_res.json()
    assert tokens_2["refresh_token"] != tokens_1["refresh_token"]

    # Replaying old refresh token must fail and revoke active sessions
    replay_res = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens_1["refresh_token"]},
    )
    assert replay_res.status_code == 401

    # Fresh session, then logout revokes both refresh and access tokens
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "student2@dau.ac.in", "password": "Password@2026"},
    )
    assert login_res.status_code == 200
    session_tokens = login_res.json()
    headers = {"Authorization": f"Bearer {session_tokens['access_token']}"}

    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": session_tokens["refresh_token"]},
    )
    assert logout_res.status_code == 200

    # Revoked access token is rejected immediately
    me_after_logout = await client.get("/api/v1/auth/me", headers=headers)
    assert me_after_logout.status_code == 401

    # Revoked refresh token is rejected
    refresh_after_logout = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": session_tokens["refresh_token"]},
    )
    assert refresh_after_logout.status_code == 401


@pytest.mark.asyncio
async def test_logout_without_body_and_unauthorized_me_rejected(client: AsyncClient) -> None:
    unauth = await client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    invalid_payload = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "short", "full_name": "A"},
    )
    assert invalid_payload.status_code == 422

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "nobodylogout@dau.ac.in",
            "password": "Password@2026",
            "full_name": "Logout Test",
        },
    )
    assert reg.status_code == 201
    access_token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    logout_res = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_after = await client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
