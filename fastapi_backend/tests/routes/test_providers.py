"""Provider contract tests are offline: no paid calls or personal journal content."""
import base64
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from app import embeddings, imagekit_media
from app.config import settings
from tests.routes.test_notebook import auth_headers

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")


def mock_provider(monkeypatch, handler):
    client_class = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client_class(**kwargs, transport=httpx.MockTransport(handler)))


@pytest.mark.asyncio
async def test_openai_orders_normalizes_and_sends_raw_text(monkeypatch):
    monkeypatch.setattr(settings, "EMBEDDING_API_KEY", "embedding-test-key")
    monkeypatch.setattr(settings, "EMBEDDING_MODEL", "text-embedding-3-small")
    monkeypatch.setattr(settings, "EMBEDDING_DIMENSIONS", 2)
    def handle(request):
        import json
        assert str(request.url) == "https://api.openai.com/v1/embeddings"
        assert request.headers["authorization"] == "Bearer embedding-test-key"
        assert json.loads(request.content) == {"input": ["fictional passage", "question"], "model": "text-embedding-3-small", "dimensions": 2, "encoding_format": "float"}
        return httpx.Response(200, json={"data": [{"index": 1, "embedding": [0, 4]}, {"index": 0, "embedding": [3, 4]}]})
    mock_provider(monkeypatch, handle)
    assert await embeddings.get_embedding_provider().embed(["fictional passage", "question"], query=True) == [[0.6, 0.8], [0.0, 1.0]]


@pytest.mark.asyncio
@pytest.mark.parametrize("items", [[], [{"index": 0, "embedding": [0, 0]}], [{"index": 0, "embedding": [1]}], [{"index": 0, "embedding": [True, 1]}], [{"index": 1, "embedding": [1, 0]}]])
async def test_openai_rejects_bad_vectors(monkeypatch, items):
    monkeypatch.setattr(settings, "EMBEDDING_API_KEY", "test-key")
    monkeypatch.setattr(settings, "EMBEDDING_DIMENSIONS", 2)
    mock_provider(monkeypatch, lambda request: httpx.Response(200, json={"data": items}))
    with pytest.raises(RuntimeError):
        await embeddings.get_embedding_provider().embed(["safe sample"])


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 403, 429, 500])
async def test_openai_reports_errors_without_leaking_provider_body(monkeypatch, status):
    monkeypatch.setattr(settings, "GENERATION_API_KEY", "fallback-test-key")
    mock_provider(monkeypatch, lambda request: httpx.Response(status, json={"error": "do-not-display-private-response"}))
    with pytest.raises(embeddings.ProviderUnavailable) as error:
        await embeddings.get_embedding_provider().embed(["safe sample"])
    assert "do-not-display" not in str(error.value)
    assert "fallback-test-key" not in str(error.value)


def test_missing_embeddings_keep_readiness_off():
    assert not embeddings.embedding_ready()
    with pytest.raises(embeddings.ProviderUnavailable):
        embeddings.get_embedding_provider()


@pytest.mark.asyncio
async def test_private_image_upload_and_owner_delivery(test_client, monkeypatch):
    headers = await auth_headers(test_client, "imagekit-owner@example.com")
    other = await auth_headers(test_client, "imagekit-other@example.com")
    user = (await test_client.get("/users/me", headers=headers)).json()
    world = (await test_client.post("/api/worlds", headers=headers, json={"name": "Provider tests"})).json()
    entry = (await test_client.post(f"/api/worlds/{world['id']}/entries", headers=headers, json={"title": "Sample map"})).json()
    monkeypatch.setattr(settings, "IMAGEKIT_PRIVATE_KEY", "private-test-key")
    monkeypatch.setattr(settings, "IMAGEKIT_URL_ENDPOINT", "https://ik.imagekit.io/test")
    monkeypatch.setattr(imagekit_media, "uuid4", lambda: SimpleNamespace(hex="a" * 32))
    file_path = f"/worldbuilding-notebook/{user['id']}/{'a' * 32}.png"
    calls = []
    def handle(request):
        calls.append(request)
        if request.method == "POST":
            assert str(request.url) == "https://upload.imagekit.io/api/v1/files/upload"
            assert b'name="isPrivateFile"\r\n\r\ntrue' in request.content
            assert str(user["id"]).encode() in request.content
            return httpx.Response(200, json={"fileId": "provider-file-id", "filePath": file_path, "isPrivateFile": True})
        assert request.url.host == "ik.imagekit.io"
        assert "ik-s" in request.url.params and "ik-t" in request.url.params
        return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
    mock_provider(monkeypatch, handle)
    upload_path = f"/api/entries/{entry['id']}/images"
    # Ownership is checked before any outbound upload.
    assert (await test_client.post(upload_path, headers=other, files={"file": ("map.png", PNG, "image/png")})).status_code == 404
    assert not calls
    response = await test_client.post(upload_path, headers=headers, files={"file": ("map.png", PNG, "image/png")}, data={"caption": "Fictional map"})
    assert response.status_code == 201, response.text
    attachment = response.json()
    assert attachment["provider"] == "imagekit"
    assert attachment["secure_url"] == f"/api/attachments/{attachment['id']}/content"
    assert "private-test-key" not in response.text
    assert (await test_client.get(attachment["secure_url"], headers=other)).status_code == 404
    image = await test_client.get(attachment["secure_url"], headers=headers)
    assert image.content == PNG
    assert image.headers["cache-control"] == "private, no-store"
    assert image.headers["content-type"] == "image/png"
    assert (await test_client.get("/api/uploads/signature", headers=headers)).status_code == 404
    # Retired signed provider fields cannot silently become external attachments.
    assert (await test_client.post(f"/api/entries/{entry['id']}/attachments", headers=headers, json={"secure_url": "https://example.com/map.png", "public_id": "forged"})).status_code == 422


@pytest.mark.asyncio
async def test_imagekit_validates_content_configuration_and_private_result(monkeypatch):
    with pytest.raises(HTTPException) as error:
        await imagekit_media.upload_private_image(PNG, "owner")
    assert error.value.status_code == 503
    monkeypatch.setattr(settings, "IMAGEKIT_PRIVATE_KEY", "private-test-key")
    monkeypatch.setattr(settings, "IMAGEKIT_URL_ENDPOINT", "https://ik.imagekit.io/test")
    with pytest.raises(HTTPException) as error:
        await imagekit_media.upload_private_image(b"<svg></svg>", "owner")
    assert error.value.status_code == 422
    with pytest.raises(HTTPException) as error:
        await imagekit_media.upload_private_image(b"x" * (imagekit_media.MAX_IMAGE_BYTES + 1), "owner")
    assert error.value.status_code == 413
    mock_provider(monkeypatch, lambda request: httpx.Response(200, json={"fileId": "x", "filePath": "/someone-else/photo.png", "isPrivateFile": False}))
    with pytest.raises(HTTPException) as error:
        await imagekit_media.upload_private_image(PNG, "owner")
    assert error.value.status_code == 502


def test_imagekit_signing_does_not_allow_other_owners_or_hosts(monkeypatch):
    monkeypatch.setattr(settings, "IMAGEKIT_PRIVATE_KEY", "private-test-key")
    monkeypatch.setattr(settings, "IMAGEKIT_URL_ENDPOINT", "https://ik.imagekit.io/test")
    with pytest.raises(HTTPException) as error:
        imagekit_media.delivery_url("/worldbuilding-notebook/other/file.png", "owner")
    assert error.value.status_code == 404
    monkeypatch.setattr(settings, "IMAGEKIT_URL_ENDPOINT", "https://example.com/test")
    with pytest.raises(HTTPException) as error:
        imagekit_media.delivery_url("/worldbuilding-notebook/owner/file.png", "owner")
    assert error.value.status_code == 503
