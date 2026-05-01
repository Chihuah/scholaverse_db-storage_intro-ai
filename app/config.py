from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # 儲存
    image_root: str = "/data/images"
    db_path: str = "/data/db-storage.sqlite3"

    # 安全
    allowed_upload_ips: str = "192.168.50.110"
    allowed_read_ips: str = "192.168.50.111,192.168.50.110"

    # 限制
    max_file_size_mb: int = 50
    allowed_extensions: str = ".png"

    # 備份
    backup_dir: str = "/data/backups"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
