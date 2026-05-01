"""手動測試腳本：向 db-storage 服務發送上傳請求"""

import argparse
import json
import sys
from pathlib import Path

try:
    import httpx
except ImportError:
    print("請先安裝 httpx: pip install httpx")
    sys.exit(1)


BASE_URL = "http://localhost:8000"

SAMPLE_METADATA = {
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

# 最小合法 PNG（1x1 透明像素）
MINIMAL_PNG = (
    b'\x89PNG\r\n\x1a\n'
    b'\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx'
    b'\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00'
    b'\x00\x00IEND\xaeB`\x82'
)


def upload_image(student_id: str, card_id: int, image_type: str, with_metadata: bool = False):
    url = f"{BASE_URL}/api/images/upload"
    filename = f"card_{card_id:03d}{'_thumb' if image_type == 'thumbnail' else ''}.png"

    data = {
        "student_id": student_id,
        "card_id": str(card_id),
        "image_type": image_type,
    }
    if with_metadata and image_type == "full":
        data["metadata"] = json.dumps(SAMPLE_METADATA)

    files = {"file": (filename, MINIMAL_PNG, "image/png")}

    print(f"\n[UPLOAD] POST {url}")
    print(f"  student_id={student_id}, card_id={card_id}, image_type={image_type}")

    with httpx.Client() as client:
        resp = client.post(url, files=files, data=data)

    print(f"  Status: {resp.status_code}")
    print(f"  Response: {json.dumps(resp.json(), indent=2, ensure_ascii=False)}")
    return resp


def check_health():
    url = f"{BASE_URL}/api/health"
    print(f"\n[HEALTH] GET {url}")
    with httpx.Client() as client:
        resp = client.get(url)
    print(f"  Status: {resp.status_code}")
    print(f"  Response: {json.dumps(resp.json(), indent=2, ensure_ascii=False)}")
    return resp


def list_cards(student_id: str):
    url = f"{BASE_URL}/api/images/list"
    print(f"\n[LIST] GET {url}?student_id={student_id}")
    with httpx.Client() as client:
        resp = client.get(url, params={"student_id": student_id})
    print(f"  Status: {resp.status_code}")
    print(f"  Response: {json.dumps(resp.json(), indent=2, ensure_ascii=False)}")
    return resp


def get_metadata(card_id: int):
    url = f"{BASE_URL}/api/metadata/{card_id}"
    print(f"\n[METADATA] GET {url}")
    with httpx.Client() as client:
        resp = client.get(url)
    print(f"  Status: {resp.status_code}")
    print(f"  Response: {json.dumps(resp.json(), indent=2, ensure_ascii=False)}")
    return resp


def run_full_demo(student_id: str, card_id: int):
    print("=" * 60)
    print(f"Demo: student_id={student_id}, card_id={card_id}")
    print("=" * 60)

    check_health()
    upload_image(student_id, card_id, "full", with_metadata=True)
    upload_image(student_id, card_id, "thumbnail")
    list_cards(student_id)
    get_metadata(card_id)


def main():
    parser = argparse.ArgumentParser(description="db-storage 手動測試腳本")
    parser.add_argument("--student-id", default="411570001", help="學生學號")
    parser.add_argument("--card-id", type=int, default=1, help="卡牌 ID")
    parser.add_argument("--image-type", choices=["full", "thumbnail", "both"], default="both")
    parser.add_argument("--with-metadata", action="store_true", help="是否附帶 metadata")
    parser.add_argument("--demo", action="store_true", help="執行完整 demo 流程")
    parser.add_argument("--health", action="store_true", help="只檢查健康狀態")
    parser.add_argument("--list", action="store_true", help="列出學生卡牌")

    args = parser.parse_args()

    if args.health:
        check_health()
    elif args.list:
        list_cards(args.student_id)
    elif args.demo:
        run_full_demo(args.student_id, args.card_id)
    else:
        if args.image_type in ("full", "both"):
            upload_image(args.student_id, args.card_id, "full", args.with_metadata)
        if args.image_type in ("thumbnail", "both"):
            upload_image(args.student_id, args.card_id, "thumbnail")


if __name__ == "__main__":
    main()
