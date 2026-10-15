from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select, text, update

from app.config import settings
from app.models import User
from tests.routes.test_notebook import auth_headers


@pytest.mark.asyncio
async def test_better_auth_sessions_preserve_owner_and_revoke_immediately(test_client, engine, db_session, monkeypatch):
    legacy_headers = await auth_headers(test_client, "better-auth-owner@example.com")
    owner = (await db_session.execute(select(User).where(User.email == "better-auth-owner@example.com"))).scalar_one()
    owner_id = str(owner.id)
    world = (await test_client.post("/api/worlds", headers=legacy_headers, json={"name": "Preserved notebook"})).json()
    async with engine.begin() as conn:
        await conn.execute(text('CREATE TABLE auth_user (id text PRIMARY KEY, email text, "emailVerified" boolean)'))
        await conn.execute(text('CREATE TABLE auth_session (token text PRIMARY KEY, "userId" text, "expiresAt" timestamptz)'))
        await conn.execute(text('INSERT INTO auth_user VALUES (:id, :email, true)'), {"id": owner_id, "email": owner.email})
        await conn.execute(text('INSERT INTO auth_session VALUES (:token, :id, :expires)'), {"token": "live-session", "id": owner_id, "expires": datetime.now(timezone.utc) + timedelta(hours=1)})
        await conn.execute(text('INSERT INTO auth_session VALUES (:token, :id, :expires)'), {"token": "expired-session", "id": owner_id, "expires": datetime.now(timezone.utc) - timedelta(hours=1)})
    monkeypatch.setattr(settings, "AUTH_MODE", "better-auth")
    try:
        live = {"Authorization": "Bearer ba_live-session"}
        result = await test_client.get("/api/worlds", headers=live)
        assert result.status_code == 200
        assert result.json()[0]["id"] == world["id"]
        assert (await test_client.get("/api/worlds", headers=legacy_headers)).status_code == 401
        assert (await test_client.get("/api/worlds", headers={"Authorization": "Bearer ba_expired-session"})).status_code == 401
        assert (await test_client.get("/api/worlds", headers={"Authorization": "Bearer ba_missing"})).status_code == 401
        await db_session.execute(update(User).where(User.id == owner.id).values(is_active=False))
        await db_session.commit()
        assert (await test_client.get("/api/worlds", headers=live)).status_code == 401
        await db_session.execute(update(User).where(User.id == owner.id).values(is_active=True))
        await db_session.commit()
        new_id = str(uuid4())
        async with engine.begin() as conn:
            await conn.execute(text('INSERT INTO auth_user VALUES (:id, :email, true)'), {"id": new_id, "email": "google-new@example.com"})
            await conn.execute(text('INSERT INTO auth_session VALUES (:token, :id, :expires)'), {"token": "new-identity", "id": new_id, "expires": datetime.now(timezone.utc) + timedelta(hours=1)})
        new_user = await test_client.get("/users/me", headers={"Authorization": "Bearer ba_new-identity"})
        assert new_user.status_code == 200
        assert new_user.json()["id"] == new_id
        assert new_user.json()["is_superuser"] is False
        assert (await test_client.get(f"/api/worlds/{world['id']}/entries", headers={"Authorization": "Bearer ba_new-identity"})).status_code == 404
        async with engine.begin() as conn:
            await conn.execute(text('DELETE FROM auth_session WHERE token=:token'), {"token": "live-session"})
        assert (await test_client.get("/api/worlds", headers=live)).status_code == 401
        assert str(owner.id) == owner_id
    finally:
        async with engine.begin() as conn:
            await conn.execute(text('DROP TABLE auth_session'))
            await conn.execute(text('DROP TABLE auth_user'))
