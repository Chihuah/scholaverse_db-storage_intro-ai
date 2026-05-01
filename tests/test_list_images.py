import pytest

from app.storage import PNG_MAGIC

VALID_PNG = PNG_MAGIC + b"\x00" * 1024


async def _upload(client, student_id, card_id, image_type="full"):
    resp = await client.post(
        "/api/images/upload",
        files={"file": ("card.png", VALID_PNG, "image/png")},
        data={"student_id": student_id, "card_id": str(card_id), "image_type": image_type},
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_list_empty(client):
    resp = await client.get("/api/images/list", params={"student_id": "999999999"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["student_id"] == "999999999"
    assert body["count"] == 0
    assert body["cards"] == []


@pytest.mark.asyncio
async def test_list_single_card(client):
    await _upload(client, "411570001", 1, "full")
    await _upload(client, "411570001", 1, "thumbnail")

    resp = await client.get("/api/images/list", params={"student_id": "411570001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 1
    card = body["cards"][0]
    assert card["card_id"] == 1
    assert card["image_path"] == "/students/411570001/cards/card_001.png"
    assert card["thumbnail_path"] == "/students/411570001/cards/card_001_thumb.png"


@pytest.mark.asyncio
async def test_list_multiple_cards(client):
    for card_id in [1, 2, 3]:
        await _upload(client, "411570001", card_id, "full")
        await _upload(client, "411570001", card_id, "thumbnail")

    resp = await client.get("/api/images/list", params={"student_id": "411570001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 3
    card_ids = [c["card_id"] for c in body["cards"]]
    assert card_ids == [1, 2, 3]


@pytest.mark.asyncio
async def test_list_no_thumbnail(client):
    """full 沒有對應 thumbnail 時，thumbnail_path 應為 null"""
    await _upload(client, "411570001", 5, "full")

    resp = await client.get("/api/images/list", params={"student_id": "411570001"})
    body = resp.json()
    assert body["count"] == 1
    assert body["cards"][0]["thumbnail_path"] is None


@pytest.mark.asyncio
async def test_list_student_isolation(client):
    """不同學生的卡牌不應互相干擾

    card_id 在系統中是全域唯一（由 ai-worker 指派），不同學生不會共用同一個 card_id。
    """
    await _upload(client, "111111111", 1, "full")   # student A: card 1
    await _upload(client, "222222222", 2, "full")   # student B: card 2
    await _upload(client, "222222222", 3, "full")   # student B: card 3

    resp = await client.get("/api/images/list", params={"student_id": "111111111"})
    assert resp.json()["count"] == 1

    resp = await client.get("/api/images/list", params={"student_id": "222222222"})
    assert resp.json()["count"] == 2
