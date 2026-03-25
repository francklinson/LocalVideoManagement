import asyncio
import os
import re
import shutil
import subprocess
import threading
from collections import OrderedDict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session, joinedload

from backend.config import (
    STREAM_CHUNK_SIZE, HLS_SEGMENT_DURATION, HLS_FFMPEG_BUFSIZE,
    HLS_READ_CHUNK_SIZE, MAX_ACTIVE_FFMPEG_PROCESSES,
)
from backend.database import get_db
from backend.models import Video, VideoTag, PlayHistory
from backend.schemas import (
    VideoOut, VideoListOut,
    TagOut,
)
from backend.services.video_scanner import scan_directory
from backend.services.ffmpeg_service import generate_thumbnail

router = APIRouter(prefix="/api/videos", tags=["videos"])


@router.get("", response_model=VideoListOut)
def list_videos(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    category_id: Optional[int] = Query(None),
    tag_id: Optional[int] = Query(None),
    favorite_only: bool = Query(False),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    db: Session = Depends(get_db),
):
    query = db.query(Video).options(joinedload(Video.tags), joinedload(Video.play_history))

    if search:
        query = query.filter(Video.file_name.ilike(f"%{search}%"))
    if category_id is not None:
        query = query.filter(Video.category_id == category_id)
    if tag_id is not None:
        query = query.join(VideoTag).filter(VideoTag.tag_id == tag_id)
    if favorite_only:
        query = query.filter(Video.is_favorite == True)

    sort_col = getattr(Video, sort_by, Video.created_at)
    if sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()

    return VideoListOut(
        items=[_video_to_out(v) for v in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/recent", response_model=list[VideoOut])
def recent_videos(limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    videos = (
        db.query(Video)
        .options(joinedload(Video.tags), joinedload(Video.play_history))
        .order_by(Video.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_video_to_out(v) for v in videos]


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int, db: Session = Depends(get_db)):
    video = (
        db.query(Video)
        .options(joinedload(Video.tags), joinedload(Video.play_history))
        .filter(Video.id == video_id)
        .first()
    )
    if not video:
        raise HTTPException(404, "视频不存在")
    return _video_to_out(video)


@router.delete("/{video_id}")
def delete_video(video_id: int, db: Session = Depends(get_db)):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    db.delete(video)
    db.commit()
    return {"message": "已删除"}


@router.post("/scan")
def trigger_scan(db: Session = Depends(get_db)):
    from backend.config import load_settings
    settings = load_settings()
    directories = settings.get("scan_directories", [])
    if not directories:
        raise HTTPException(400, "请先在设置中配置扫描目录")

    total = {"added": 0, "updated": 0, "removed": 0, "skipped": 0}
    for d in directories:
        result = scan_directory(d, db)
        for key in total:
            total[key] += result.get(key, 0)

    return total


@router.post("/scan/{directory:path}")
def scan_single_dir(directory: str, db: Session = Depends(get_db)):
    result = scan_directory(directory, db)
    return result


# ─── 原生格式流传输（异步非阻塞） ───
@router.get("/{video_id}/stream")
async def stream_video(
    video_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    ext = os.path.splitext(video.file_path)[1].lower()
    native_formats = {".mp4", ".webm", ".m4v", ".ogg"}

    if ext in native_formats:
        return await _stream_native(video, request)
    else:
        raise HTTPException(400, "请使用 HLS 端点播放该格式")


async def _stream_native(video, request: Request):
    """浏览器原生格式 (mp4/webm)，异步分块传输 + Range 支持。"""
    file_size = os.path.getsize(video.file_path)
    range_header = request.headers.get("range", "")

    ext = os.path.splitext(video.file_path)[1].lower()
    media_types = {
        ".mp4": "video/mp4", ".webm": "video/webm", ".m4v": "video/mp4",
    }
    media_type = media_types.get(ext, "video/mp4")

    common_headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(file_size),
        "X-Content-Duration": str(video.duration or 0),
    }

    if not range_header:
        return FileResponse(
            video.file_path,
            media_type=media_type,
            headers=common_headers,
        )

    # 解析 Range 头
    range_match = re.match(r"bytes=(\d*)-(\d*)", range_header)
    if not range_match:
        return FileResponse(
            video.file_path,
            media_type=media_type,
            headers=common_headers,
        )

    start = int(range_match.group(1)) if range_match.group(1) else 0
    end = int(range_match.group(2)) if range_match.group(2) else file_size - 1
    end = min(end, file_size - 1)
    content_length = end - start + 1

    async def iter_file():
        """异步文件迭代器，不阻塞事件循环。"""
        loop = asyncio.get_event_loop()
        with open(video.file_path, "rb") as f:
            f.seek(start)
            remaining = content_length
            while remaining > 0:
                chunk_size = min(STREAM_CHUNK_SIZE, remaining)
                data = await loop.run_in_executor(None, f.read, chunk_size)
                if not data:
                    break
                remaining -= len(data)
                yield data

    return StreamingResponse(
        iter_file(),
        status_code=206,
        media_type=media_type,
        headers={
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(content_length),
            "Cache-Control": "public, max-age=86400",
        },
    )


def _stream_remux(video):
    """非原生格式，返回 HLS playlist URL"""
    raise HTTPException(400, "请使用 HLS 端点播放该格式")


# ─── FFmpeg 进程管理（带上限的 LRU 缓存） ───
_active_processes: OrderedDict[str, subprocess.Popen] = {}
_processes_lock = threading.Lock()


def _cleanup_old_process(key: str):
    """清理指定 key 的旧 FFmpeg 进程。"""
    with _processes_lock:
        old = _active_processes.pop(key, None)
        if old and old.poll() is None:
            old.kill()
            old.wait()


def _evict_excess_processes():
    """当活跃进程超过上限时，淘汰最旧的进程。"""
    while len(_active_processes) >= MAX_ACTIVE_FFMPEG_PROCESSES:
        # FIFO 淘汰最早的进程
        oldest_key, oldest_proc = _active_processes.popitem(last=False)
        if oldest_proc.poll() is None:
            try:
                oldest_proc.kill()
                oldest_proc.wait(timeout=2)
            except Exception:
                pass


@router.get("/{video_id}/hls/playlist.m3u8")
def hls_playlist(video_id: int, db: Session = Depends(get_db)):
    """生成 HLS m3u8 播放列表"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    duration = video.duration or 0
    if duration <= 0:
        raise HTTPException(500, "视频时长未知")

    segment_duration = HLS_SEGMENT_DURATION
    total_segments = int(duration / segment_duration) + 1

    lines = ["#EXTM3U", "#EXT-X-VERSION:3", f"#EXT-X-TARGETDURATION:{segment_duration}"]
    # 启用独立分片，允许浏览器并行请求
    lines.append("#EXT-X-PLAYLIST-TYPE:VOD")
    for i in range(total_segments):
        seg_start = i * segment_duration
        seg_len = min(segment_duration, duration - seg_start)
        if seg_len <= 0:
            break
        lines.append(f"#EXTINF:{seg_len:.3f},")
        lines.append(f"segment/{seg_start}.ts")
    lines.append("#EXT-X-ENDLIST")

    content = "\n".join(lines) + "\n"
    return PlainTextResponse(
        content=content,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/{video_id}/hls/segment/{start_time}.ts")
def hls_segment(video_id: int, start_time: int, db: Session = Depends(get_db)):
    """用 FFmpeg 生成指定时间段的 TS 分片，带进程上限和 -analyzeduration 优化。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise HTTPException(500, "FFmpeg 未安装")

    # 清理该视频+时间的旧分片进程
    proc_key = f"{video_id}:{start_time}"
    _cleanup_old_process(proc_key)

    # 淘汰多余进程
    _evict_excess_processes()

    segment_duration = HLS_SEGMENT_DURATION
    file_size = os.path.getsize(video.file_path)

    # 根据文件大小动态调整 FFmpeg 探测参数，大文件加速 seek
    analyzeduration = "2M" if file_size < 2 * 1024 * 1024 * 1024 else "5M"
    probesize = analyzeduration

    cmd = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error",
        "-analyzeduration", analyzeduration,
        "-probesize", probesize,
        "-ss", str(start_time),
        "-i", video.file_path,
        "-t", str(segment_duration),
        "-c:v", "copy", "-c:a", "copy",
        "-f", "mpegts",
        "-bsf:v", "h264_mp4toannexb",
        "-flush_packets", "1",
        "pipe:1",
    ]

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=HLS_FFMPEG_BUFSIZE,
    )

    with _processes_lock:
        _active_processes[proc_key] = process

    def iter_segment():
        try:
            while True:
                chunk = process.stdout.read(HLS_READ_CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk
        finally:
            with _processes_lock:
                _active_processes.pop(proc_key, None)
            if process.poll() is None:
                process.kill()
                process.wait()

    return StreamingResponse(
        iter_segment(),
        media_type="video/mp2t",
        headers={"Cache-Control": "max-age=3600"},
    )


@router.get("/{video_id}/thumbnail")
def get_thumbnail(video_id: int, db: Session = Depends(get_db)):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video or not video.thumbnail_path:
        raise HTTPException(404, "缩略图不存在")
    if not os.path.exists(video.thumbnail_path):
        # Try to regenerate
        video.thumbnail_path = generate_thumbnail(video.file_path, video.id)
        db.commit()
        if not video.thumbnail_path:
            raise HTTPException(404, "无法生成缩略图")

    return FileResponse(video.thumbnail_path, media_type="image/jpeg")


@router.put("/{video_id}/category")
def update_video_category(video_id: int, category_id: Optional[int] = Query(None), db: Session = Depends(get_db)):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    video.category_id = category_id
    db.commit()
    return {"message": "分类已更新"}


@router.put("/{video_id}/tags")
def update_video_tags(video_id: int, tag_ids: list[int], db: Session = Depends(get_db)):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    # Clear existing tags
    db.query(VideoTag).filter(VideoTag.video_id == video_id).delete()
    # Add new tags
    for tid in tag_ids:
        vt = VideoTag(video_id=video_id, tag_id=tid)
        db.add(vt)
    db.commit()
    return {"message": "标签已更新"}


@router.put("/{video_id}/favorite")
def toggle_favorite(video_id: int, db: Session = Depends(get_db)):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    video.is_favorite = not video.is_favorite
    db.commit()
    return {"is_favorite": video.is_favorite}


def _video_to_out(video: Video) -> VideoOut:
    return VideoOut(
        id=video.id,
        file_path=video.file_path,
        file_name=video.file_name,
        file_size=video.file_size,
        duration=video.duration,
        width=video.width,
        height=video.height,
        video_codec=video.video_codec,
        audio_codec=video.audio_codec,
        format_name=video.format_name,
        thumbnail_path=video.thumbnail_path,
        category_id=video.category_id,
        is_favorite=video.is_favorite,
        created_at=video.created_at,
        tags=[TagOut(id=t.id, name=t.name, color=t.color) for t in video.tags],
    )
