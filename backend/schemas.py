from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel


# --- Video ---
class VideoBase(BaseModel):
    file_path: str
    file_name: str


class VideoOut(BaseModel):
    id: int
    file_path: str
    file_name: str
    file_size: int
    duration: float
    width: int
    height: int
    video_codec: str
    audio_codec: str
    format_name: str
    thumbnail_path: str
    snapshots: List[str] = []  # 8张快照的URL列表
    created_at: datetime
    tags: List["TagOut"] = []

    class Config:
        from_attributes = True


class VideoListOut(BaseModel):
    items: List[VideoOut]
    total: int
    page: int
    page_size: int


# --- Tag ---
class TagCreate(BaseModel):
    name: str
    color: str = "#409EFF"


class TagUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None


class TagOut(BaseModel):
    id: int
    name: str
    color: str

    class Config:
        from_attributes = True

# --- Settings ---
class SettingsOut(BaseModel):
    scan_directories: List[str]
    image_directories: List[str] = []
    theme: str = "dark"


class SettingsUpdate(BaseModel):
    scan_directories: Optional[List[str]] = None
    image_directories: Optional[List[str]] = None
    theme: Optional[str] = None


# --- Image ---
class ImageOut(BaseModel):
    id: int
    file_path: str
    file_name: str
    file_size: int
    width: int
    height: int
    format_name: str
    created_at: datetime
    tags: List["TagOut"] = []

    class Config:
        from_attributes = True


class ImageListOut(BaseModel):
    items: List[ImageOut]
    total: int
    page: int
    page_size: int


# --- Stats ---
class StatsOut(BaseModel):
    total_videos: int
    total_size: int
    total_duration: float
    total_tags: int
    total_images: int = 0
    recent_videos: List[VideoOut] = []
