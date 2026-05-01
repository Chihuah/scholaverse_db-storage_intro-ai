import json
import pytest
from pathlib import Path

from app.storage import PNG_MAGIC

VALID_PNG = PNG_MAGIC + b"\x00" * 1024
INVALID_FILE = b"this is not a png file at all"


@pytest.mark.asyncio
async def test_upload_full_image(client):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_001.png", VALID_PNG, "image/png")},
        data={"student_id": "411570001", "card_id": "1", "image_type": "full"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["image_path"] == "/students/411570001/cards/card_001.png"
    assert body["file_size"] == len(VALID_PNG)
    assert "stored_at" in body


@pytest.mark.asyncio
async def test_upload_thumbnail(client):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_001_thumb.png", VALID_PNG, "image/png")},
        data={"student_id": "411570001", "card_id": "1", "image_type": "thumbnail"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["image_path"] == "/students/411570001/cards/card_001_thumb.png"


@pytest.mark.asyncio
async def test_upload_idempotent(client):
    """重複上傳同一張圖應覆蓋，回傳 201"""
    for _ in range(2):
        resp = await client.post(
            "/api/images/upload",
            files={"file": ("card_001.png", VALID_PNG, "image/png")},
            data={"student_id": "411570001", "card_id": "1", "image_type": "full"},
        )
        assert resp.status_code == 201


@pytest.mark.asyncio
async def test_upload_invalid_format(client):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_001.jpg", INVALID_FILE, "image/jpeg")},
        data={"student_id": "411570001", "card_id": "1", "image_type": "full"},
    )
    assert resp.status_code == 400
    assert "Invalid file format" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upload_file_too_large(client):
    from app.config import settings
    settings.max_file_size_mb = 1
    large_content = PNG_MAGIC + b"\x00" * (2 * 1024 * 1024)  # 2MB

    resp = await client.post(
        "/api/images/upload",
        files={"file": ("big.png", large_content, "image/png")},
        data={"student_id": "411570001", "card_id": "1", "image_type": "full"},
    )
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upload_with_metadata(client):
    meta = {
        "prompt": "A noble elf mage",
        "model_name": "Z-Image-Turbo",
        "lora_used": "<lora:fantasy:0.5>",
        "seed": 42,
        "steps": 10,
        "cfg_scale": 1.0,
        "width": 880,
        "height": 1280,
        "generation_time_ms": 45000,
        "generated_at": "2026-02-24T10:00:00+00:00",
    }
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_042.png", VALID_PNG, "image/png")},
        data={
            "student_id": "411570001",
            "card_id": "42",
            "image_type": "full",
            "metadata": json.dumps(meta),
        },
    )
    assert resp.status_code == 201

    # Verify metadata was stored by querying the metadata endpoint
    meta_resp = await client.get("/api/metadata/42")
    assert meta_resp.status_code == 200
    body = meta_resp.json()
    assert body["prompt"] == "A noble elf mage"
    assert body["model_name"] == "Z-Image-Turbo"
    assert body["seed"] == 42


@pytest.mark.asyncio
async def test_upload_thumbnail_metadata_not_stored(client):
    """thumbnail 上傳不應寫入 generation_metadata"""
    meta = {"prompt": "test", "model_name": "test-model"}
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_001_thumb.png", VALID_PNG, "image/png")},
        data={
            "student_id": "411570001",
            "card_id": "1",
            "image_type": "thumbnail",
            "metadata": json.dumps(meta),
        },
    )
    assert resp.status_code == 201

    # metadata endpoint should 404 since no 'full' image was uploaded
    meta_resp = await client.get("/api/metadata/1")
    assert meta_resp.status_code == 404
