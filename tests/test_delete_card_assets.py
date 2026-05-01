import json
from pathlib import Path

import pytest

from app.config import settings
from app.storage import PNG_MAGIC

VALID_PNG = PNG_MAGIC + b"\x00" * 1024


async def _upload(client, card_id: str, image_type: str, metadata: dict | None = None):
    data = {
        "student_id": "411570001",
        "card_id": card_id,
        "image_type": image_type,
    }
    if metadata is not None:
        data["metadata"] = json.dumps(metadata)

    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card.png", VALID_PNG, "image/png")},
        data=data,
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_delete_card_assets_success(client):
    await _upload(
        client,
        "7",
        "full",
        metadata={"prompt": "test prompt", "model_name": "test-model"},
    )
    await _upload(client, "7", "thumbnail")

    resp = await client.delete("/api/images/card/7")
    assert resp.status_code == 200
    body = resp.json()
    assert body["card_id"] == 7
    assert body["deleted_files"] == 2
    assert body["deleted_image_rows"] == 2
    assert body["deleted_metadata_rows"] == 1

    full_path = Path(settings.image_root) / "students/411570001/cards/card_007.png"
    thumb_path = Path(settings.image_root) / "students/411570001/cards/card_007_thumb.png"
    assert not full_path.exists()
    assert not thumb_path.exists()

    get_full = await client.get("/api/images/students/411570001/cards/card_007.png")
    assert get_full.status_code == 404

    meta_resp = await client.get("/api/metadata/7")
    assert meta_resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_card_assets_not_found(client):
    resp = await client.delete("/api/images/card/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Card assets not found"
