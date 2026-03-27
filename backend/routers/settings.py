from fastapi import APIRouter, Depends

from backend.config import load_settings, save_settings
from backend.schemas import SettingsOut, SettingsUpdate
from backend.services.ffmpeg_service import is_ffmpeg_available
from backend.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def get_settings():
    settings = load_settings()
    return SettingsOut(**settings)


@router.put("", response_model=SettingsOut)
def update_settings(data: SettingsUpdate, db: Session = Depends(get_db)):
    from backend.models import Video, Image
    
    settings = load_settings()
    
    # 检查扫描目录是否被修改且变为空
    if data.scan_directories is not None:
        # 如果新的扫描目录为空列表，清空所有视频数据
        if not data.scan_directories:
            # 删除所有视频记录
            all_videos = db.query(Video).all()
            for video in all_videos:
                db.delete(video)
            db.commit()
        settings["scan_directories"] = data.scan_directories
    
    # 检查图片扫描目录是否被修改且变为空
    if data.image_directories is not None:
        # 如果新的图片扫描目录为空列表，清空所有图片数据
        if not data.image_directories:
            # 删除所有图片记录
            all_images = db.query(Image).all()
            for image in all_images:
                db.delete(image)
            db.commit()
        settings["image_directories"] = data.image_directories
    
    if data.theme is not None:
        settings["theme"] = data.theme
    
    save_settings(settings)
    return SettingsOut(**settings)


@router.get("/ffmpeg")
def check_ffmpeg():
    return {"available": is_ffmpeg_available()}
