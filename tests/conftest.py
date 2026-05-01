import pytest
from pathlib import Path
from httpx import AsyncClient, ASGITransport

from app.config import settings


@pytest.fixture(autouse=True)
def temp_dirs(tmp_path):
    """每次測試使用臨時目錄，並 bypass IP 白名單"""
    settings.image_root = str(tmp_path / "images")
    settings.db_path = str(tmp_path / "test.sqlite3")
    # httpx ASGITransport 預設 client=("127.0.0.1", 123)
    settings.allowed_upload_ips = "127.0.0.1"
    settings.allowed_read_ips = "127.0.0.1"
    Path(settings.image_root).mkdir(parents=True)
    return tmp_path


@pytest.fixture
async def client(temp_dirs):
    """temp_dirs 明確列為依賴，確保 settings 在 client 建立前已更新"""
    from main import app
    from app.database import init_db
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
