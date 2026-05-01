from pydantic import BaseModel


# === Upload ===

class UploadResponse(BaseModel):
    image_path: str
    file_size: int
    stored_at: str


# === Image List ===

class CardImageInfo(BaseModel):
    card_id: int
    image_path: str
    thumbnail_path: str | None = None
    file_size: int
    created_at: str

class ImageListResponse(BaseModel):
    student_id: str
    count: int
    cards: list[CardImageInfo]


# === Metadata ===

class ImageFile(BaseModel):
    image_path: str
    file_size: int

class DimensionsInfo(BaseModel):
    width: int | None = None
    height: int | None = None

class MetadataResponse(BaseModel):
    card_id: int
    student_id: str
    prompt: str | None = None
    model_name: str | None = None
    lora_used: str | None = None
    seed: int | None = None
    steps: int | None = None
    cfg_scale: float | None = None
    dimensions: DimensionsInfo | None = None
    generation_time_ms: int | None = None
    generated_at: str | None = None
    # Cloud-generation metadata (Phase 1a+)
    backend_used: str = "local"
    cloud_model: str | None = None
    cloud_mode: str | None = None
    cloud_quality: str | None = None
    fallback_from_cloud: bool = False
    cloud_error: str | None = None
    reference_card_id: int | None = None
    images: dict[str, ImageFile] = {}


# === Health ===

class DiskUsage(BaseModel):
    total_gb: float
    used_gb: float
    free_gb: float
    usage_percent: float

class HealthResponse(BaseModel):
    status: str
    disk_usage: DiskUsage
    db_connected: bool
    total_images: int
    total_students: int
