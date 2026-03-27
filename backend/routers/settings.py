from fastapi import APIRouter

from backend.config import load_settings, save_settings
from backend.schemas import SettingsOut, SettingsUpdate
from backend.services.ffmpeg_service import is_ffmpeg_available

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def get_settings():
    settings = load_settings()
    return SettingsOut(**settings)


@router.put("", response_model=SettingsOut)
def update_settings(data: SettingsUpdate):
    settings = load_settings()
    if data.scan_directories is not None:
        settings["scan_directories"] = data.scan_directories
    if data.image_directories is not None:
        settings["image_directories"] = data.image_directories
    if data.theme is not None:
        settings["theme"] = data.theme
    save_settings(settings)
    return SettingsOut(**settings)


@router.get("/ffmpeg")
def check_ffmpeg():
    return {"available": is_ffmpeg_available()}
