from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models import PlayHistory, Video
from backend.schemas import VideoOut, TagOut

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("", response_model=list[VideoOut])
def get_history(limit: int = 20, db: Session = Depends(get_db)):
    records = (
        db.query(PlayHistory)
        .options(joinedload(PlayHistory.video))
        .order_by(PlayHistory.last_played.desc())
        .limit(limit)
        .all()
    )
    result = []
    for r in records:
        if not r.video:
            continue
        v = r.video
        result.append(VideoOut(
            id=v.id,
            file_path=v.file_path,
            file_name=v.file_name,
            file_size=v.file_size,
            duration=v.duration,
            width=v.width,
            height=v.height,
            video_codec=v.video_codec,
            audio_codec=v.audio_codec,
            format_name=v.format_name,
            thumbnail_path=v.thumbnail_path,
            category_id=v.category_id,
            is_favorite=v.is_favorite,
            created_at=v.created_at,
            tags=[TagOut(id=t.id, name=t.name, color=t.color) for t in v.tags],
        ))
    return result
