import json
import pytest

from app.storage import PNG_MAGIC

VALID_PNG = PNG_MAGIC + b"\x00" * 1024

SAMPLE_META = {
    "prompt": "A noble elf mage standing in an ancient forest",
    "model_name": "Z-Image-Turbo",
    "lora_used": "<lora:moode_fantasy_Impressions:0.5>",
    "seed": -1,
    "steps": 10,
    "cfg_scale": 1.0,
    "width": 880,
    "height": 1280,
    "generation_time_ms": 45000,
    "generated_at": "2026-02-24T10:00:00+00:00",
}


async def _upload_full_with_meta(client, card_id=42, student_id="411570001", meta=None):
    data = {
        "student_id": student_id,
        "card_id": str(card_id),
        "image_type": "full",
    }
    if meta is not None:
        data["metadata"] = json.dumps(meta)
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card.png", VALID_PNG, "image/png")},
        data=data,
    )
    assert resp.status_code == 201
    return resp.json()


async def _upload_thumbnail(client, card_id=42, student_id="411570001"):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card_thumb.png", VALID_PNG, "image/png")},
        data={"student_id": student_id, "card_id": str(card_id), "image_type": "thumbnail"},
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_metadata_not_found(client):
    resp = await client.get("/api/metadata/9999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Card not found"


@pytest.mark.asyncio
async def test_metadata_full_response(client):
    await _upload_full_with_meta(client, card_id=42, meta=SAMPLE_META)
    await _upload_thumbnail(client, card_id=42)

    resp = await client.get("/api/metadata/42")
    assert resp.status_code == 200
    body = resp.json()

    assert body["card_id"] == 42
    assert body["student_id"] == "411570001"
    assert body["prompt"] == SAMPLE_META["prompt"]
    assert body["model_name"] == SAMPLE_META["model_name"]
    assert body["lora_used"] == SAMPLE_META["lora_used"]
    assert body["seed"] == SAMPLE_META["seed"]
    assert body["steps"] == SAMPLE_META["steps"]
    assert body["cfg_scale"] == SAMPLE_META["cfg_scale"]
    assert body["dimensions"]["width"] == SAMPLE_META["width"]
    assert body["dimensions"]["height"] == SAMPLE_META["height"]
    assert body["generation_time_ms"] == SAMPLE_META["generation_time_ms"]

    # images 欄位
    assert "full" in body["images"]
    assert body["images"]["full"]["image_path"] == "/students/411570001/cards/card_042.png"
    assert "thumbnail" in body["images"]
    assert body["images"]["thumbnail"]["image_path"] == "/students/411570001/cards/card_042_thumb.png"


@pytest.mark.asyncio
async def test_metadata_no_thumbnail(client):
    """只有 full image、無 thumbnail 時，images 只有 full"""
    await _upload_full_with_meta(client, card_id=10, meta=SAMPLE_META)

    resp = await client.get("/api/metadata/10")
    assert resp.status_code == 200
    body = resp.json()
    assert "full" in body["images"]
    assert "thumbnail" not in body["images"]


@pytest.mark.asyncio
async def test_metadata_card_without_generation_metadata(client):
    """只上傳 full image 但沒有 metadata → generation_metadata 表沒有記錄 → 404"""
    await _upload_full_with_meta(client, card_id=7, meta=None)

    resp = await client.get("/api/metadata/7")
    assert resp.status_code == 404
