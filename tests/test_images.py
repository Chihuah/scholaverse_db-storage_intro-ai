import pytest
from pathlib import Path

from app.storage import PNG_MAGIC

VALID_PNG = PNG_MAGIC + b"\x00" * 1024


async def _upload_image(client, student_id="411570001", card_id="1", image_type="full"):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card.png", VALID_PNG, "image/png")},
        data={"student_id": student_id, "card_id": card_id, "image_type": image_type},
    )
    assert resp.status_code == 201
    return resp.json()


@pytest.mark.asyncio
async def test_get_image_ok(client):
    await _upload_image(client)
    resp = await client.get("/api/images/students/411570001/cards/card_001.png")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.content == VALID_PNG


@pytest.mark.asyncio
async def test_get_image_not_found(client):
    resp = await client.get("/api/images/students/411570001/cards/card_999.png")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Image not found"


@pytest.mark.asyncio
async def test_get_image_path_traversal_dotdot(client):
    # httpx (and HTTP in general) normalizes ".." in URLs before sending,
    # so "students/../../../etc/passwd" → "/etc/passwd" which doesn't match
    # the /api/images/{path} route → 404 from FastAPI.
    # resolve_safe_path protection is validated in test_storage.py.
    resp = await client.get("/api/images/students/../../../etc/passwd")
    assert resp.status_code in (400, 404)


@pytest.mark.asyncio
async def test_get_image_path_traversal_encoded(client):
    # Same URL normalization applies here.
    resp = await client.get("/api/images/../../../etc/passwd")
    assert resp.status_code in (400, 404)


@pytest.mark.asyncio
async def test_get_thumbnail(client):
    await _upload_image(client, image_type="thumbnail")
    resp = await client.get("/api/images/students/411570001/cards/card_001_thumb.png")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
