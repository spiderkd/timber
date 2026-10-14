import asyncio

from fastapi_users.db import SQLAlchemyUserDatabase
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import settings
from app.database import get_async_session, get_user_db
from app.main import app
from app.models import User
from tests.routes.test_notebook import auth_headers


@pytest.mark.asyncio
async def test_concurrent_edits_allow_exactly_one_winner(test_client, engine):
    headers = await auth_headers(test_client, "concurrent@example.com")
    world = (await test_client.post("/api/worlds", headers=headers, json={"name": "Concurrent"})).json()
    entry = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Original"})).json()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async def session():
        async with factory() as db:
            yield db
    async def users():
        async with factory() as db:
            yield SQLAlchemyUserDatabase(db, User)
    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_async_session] = session
    app.dependency_overrides[get_user_db] = users
    try:
        path = f"/api/entries/{entry['id']}"
        results = await asyncio.gather(*[test_client.patch(path, headers=headers, json={"title": title, "expected_revision": 1}) for title in ["First tab", "Second tab"]])
        assert sorted(result.status_code for result in results) == [200, 409]
        saved = (await test_client.get(path, headers=headers)).json()
        assert saved["revision_number"] == 2
        revisions = (await test_client.get(f"{path}/revisions", headers=headers)).json()
        assert len(revisions) == 2
        assert (await test_client.patch(path, headers=headers, json={"title": "No revision guard"})).status_code == 422
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


