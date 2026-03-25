from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models import Video, Category, Tag, PlayHistory
from backend.schemas import StatsOut, VideoOut, TagOut

router = APIRouter(prefix="/api", tags=["stats"])


@router.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
    total_videos = db.query(func.count(Video.id)).scalar() or 0
    total_size = db.query(func.sum(Video.file_size)).scalar() or 0
    total_duration = db.query(func.sum(Video.duration)).scalar() or 0
    total_categories = db.query(func.count(Category.id)).scalar() or 0
    total_tags = db.query(func.count(Tag.id)).scalar() or 0

    recent = (
        db.query(Video)
        .options(joinedload(Video.tags), joinedload(Video.play_history))
        .order_by(Video.created_at.desc())
        .limit(10)
        .all()
    )

    recent_out = []
    for v in recent:
        progress = 0
        if v.play_history:
            progress = v.play_history.progress
        recent_out.append(VideoOut(
            id=v.id, file_path=v.file_path, file_name=v.file_name,
            file_size=v.file_size, duration=v.duration, width=v.width,
            height=v.height, video_codec=v.video_codec, audio_codec=v.audio_codec,
            format_name=v.format_name, thumbnail_path=v.thumbnail_path,
            category_id=v.category_id, is_favorite=v.is_favorite,
            created_at=v.created_at,
            tags=[TagOut(id=t.id, name=t.name, color=t.color) for t in v.tags],
            progress=progress,
        ))

    return StatsOut(
        total_videos=total_videos,
        total_size=total_size,
        total_duration=total_duration,
        total_categories=total_categories,
        total_tags=total_tags,
        recent_videos=recent_out,
    )
