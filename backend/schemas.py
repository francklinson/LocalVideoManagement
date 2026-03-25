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
    category_id: Optional[int]
    is_favorite: bool
    created_at: datetime
    tags: List["TagOut"] = []

    class Config:
        from_attributes = True


class VideoListOut(BaseModel):
    items: List[VideoOut]
    total: int
    page: int
    page_size: int


# --- Category ---
class CategoryCreate(BaseModel):
    name: str
    parent_id: Optional[int] = None


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None


class CategoryOut(BaseModel):
    id: int
    name: str
    parent_id: Optional[int]
    sort_order: int
    video_count: int = 0
    children: List["CategoryOut"] = []

    class Config:
        from_attributes = True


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
    theme: str = "dark"


class SettingsUpdate(BaseModel):
    scan_directories: Optional[List[str]] = None
    theme: Optional[str] = None


# --- Stats ---
class StatsOut(BaseModel):
    total_videos: int
    total_size: int
    total_duration: float
    total_categories: int
    total_tags: int
    recent_videos: List[VideoOut] = []
