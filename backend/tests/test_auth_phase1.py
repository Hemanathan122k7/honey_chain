"""
Phase 1 tests: auth endpoints and role isolation.
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient


BEEKEEPER_A = {"email": "alice@test.com", "password": "Alice1234!", "full_name": "Alice"}
BEEKEEPER_B = {"email": "bob@test.com", "password": "Bob12345!", "full_name": "Bob"}


async def register_and_login(client: AsyncClient, payload: dict) -> str:
    """Register user and return access token."""
    r = await client.post("/api/v1/auth/register", json=payload)
    assert r.status_code == 201, r.text
    r = await client.post("/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    r = await client.post("/api/v1/auth/register", json=BEEKEEPER_A)
    assert r.status_code == 201
    data = r.json()
    assert data["email"] == BEEKEEPER_A["email"]
    assert data["role"] == "BEEKEEPER"
    assert "hashed_password" not in data  # never leak hash


@pytest.mark.asyncio
async def test_duplicate_email_rejected(client: AsyncClient):
    r1 = await client.post("/api/v1/auth/register", json=BEEKEEPER_A)
    # either 201 (first run) or 409 (already exists in this session)
    assert r1.status_code in (201, 409)
    r2 = await client.post("/api/v1/auth/register", json=BEEKEEPER_A)
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_invalid_credentials(client: AsyncClient):
    r = await client.post("/api/v1/auth/login", json={"email": "nobody@test.com", "password": "wrong"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_endpoint(client: AsyncClient):
    token = await register_and_login(client, BEEKEEPER_A)
    r = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["email"] == BEEKEEPER_A["email"]


@pytest.mark.asyncio
async def test_token_refresh(client: AsyncClient):
    await client.post("/api/v1/auth/register", json=BEEKEEPER_A)
    login = await client.post("/api/v1/auth/login", json={"email": BEEKEEPER_A["email"], "password": BEEKEEPER_A["password"]})
    refresh = login.json()["refresh_token"]
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 200
    assert "access_token" in r.json()


@pytest.mark.asyncio
async def test_role_isolation_hive(client: AsyncClient):
    """Beekeeper B cannot read beekeeper A's hive."""
    token_a = await register_and_login(client, BEEKEEPER_A)
    token_b = await register_and_login(client, BEEKEEPER_B)

    # A creates a hive
    r = await client.post(
        "/api/v1/hives",
        json={"name": "Alice's Hive", "tare_weight_kg": 10.0},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r.status_code == 201
    hive_id = r.json()["id"]

    # B tries to read A's hive — must fail
    r = await client.get(
        f"/api/v1/hives/{hive_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert r.status_code == 404  # not 403 to avoid enumeration attacks


@pytest.mark.asyncio
async def test_weak_password_rejected(client: AsyncClient):
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "weak@test.com", "password": "short", "full_name": "Weak"},
    )
    assert r.status_code == 422  # Pydantic validation error


@pytest.mark.asyncio
async def test_bearer_required(client: AsyncClient):
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 403  # no credentials


@pytest.mark.asyncio
async def test_hive_list_isolation(client: AsyncClient):
    """Each beekeeper only sees their own hives."""
    token_a = await register_and_login(client, BEEKEEPER_A)
    token_b = await register_and_login(client, BEEKEEPER_B)

    await client.post("/api/v1/hives", json={"name": "Alpha Hive"}, headers={"Authorization": f"Bearer {token_a}"})
    await client.post("/api/v1/hives", json={"name": "Beta Hive"}, headers={"Authorization": f"Bearer {token_b}"})

    r_a = await client.get("/api/v1/hives", headers={"Authorization": f"Bearer {token_a}"})
    r_b = await client.get("/api/v1/hives", headers={"Authorization": f"Bearer {token_b}"})

    hive_names_a = {h["name"] for h in r_a.json()}
    hive_names_b = {h["name"] for h in r_b.json()}

    # No cross-contamination
    assert not (hive_names_a & hive_names_b), "Role isolation breach: shared hives visible"
