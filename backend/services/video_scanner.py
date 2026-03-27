import os
import shutil
import subprocess
import logging
from pathlib import Path
from datetime import datetime

from sqlalchemy.orm import Session

from backend.models import Video
from backend.config import SUPPORTED_EXTENSIONS
from backend.services.ffmpeg_service import get_video_metadata, generate_thumbnail, generate_snapshots

logger = logging.getLogger(__name__)


def _ensure_mp4_faststart(file_path: str):
    """扫描时对 MP4 文件执行 faststart，确保 moov atom 在文件头部。"""
    ext = Path(file_path).suffix.lower()
    if ext != ".mp4":
        return

    try:
        with open(file_path, "rb") as f:
            header = f.read(4096)
    except Exception:
        return

    # 快速检测 moov 是否已在头部
    pos = 0
    while pos < len(header) - 8:
        size = int.from_bytes(header[pos:pos + 4], "big")
        atom_type = header[pos + 4:pos + 8]
        if atom_type == b"moov":
            return  # 已在头部，无需处理
        if atom_type == b"mdat":
            break  # moov 在后面，需要 faststart
        if size <= 0 or size > len(header):
            break
        pos += size

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return

    temp_path = file_path + ".faststart.tmp"
    cmd = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error",
        "-i", file_path, "-c", "copy",
        "-movflags", "+faststart", "-y", temp_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=600)
        if result.returncode == 0 and os.path.exists(temp_path):
            os.replace(temp_path, file_path)
    except Exception:
        pass
    finally:
        if os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError:
                pass


def scan_directory(directory: str, db: Session) -> dict:
    """Scan a directory for video files and add/update them in the database."""
    dir_path = Path(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        return {"error": f"目录不存在: {directory}"}

    added = 0
    updated = 0
    skipped = 0

    # Collect all existing paths for this directory
    existing_paths = {
        v.file_path: v
        for v in db.query(Video).filter(Video.file_path.like(f"{directory}%")).all()
    }

    scanned_paths = set()

    for root, _dirs, files in os.walk(directory):
        for filename in files:
            file_path = os.path.join(root, filename)
            ext = Path(filename).suffix.lower()

            if ext not in SUPPORTED_EXTENSIONS:
                continue

            scanned_paths.add(file_path)

            # Check if file already exists and hasn't been modified
            if file_path in existing_paths:
                existing_video = existing_paths[file_path]
                stat = os.stat(file_path)
                if existing_video.file_size == stat.st_size:
                    skipped += 1
                    continue

            # Extract metadata
            meta = get_video_metadata(file_path)
            if not meta:
                skipped += 1
                continue

            # Check if video already in DB (update)
            video = db.query(Video).filter_by(file_path=file_path).first()

            if video:
                # Check if file content changed (size or duration changed significantly)
                file_changed = (
                    video.file_size != meta["file_size"] or
                    abs(video.duration - meta["duration"]) > 1.0 or
                    video.width != meta["width"] or
                    video.height != meta["height"]
                )
                
                video.file_size = meta["file_size"]
                video.duration = meta["duration"]
                video.width = meta["width"]
                video.height = meta["height"]
                video.video_codec = meta["video_codec"]
                video.audio_codec = meta["audio_codec"]
                video.format_name = meta["format_name"]
                
                if not video.thumbnail_path:
                    video.thumbnail_path = generate_thumbnail(file_path, video.id)
                
                # Generate snapshots if not exists or file changed
                if meta["duration"] > 0:
                    if not video.snapshots_path or file_changed:
                        if file_changed:
                            video.snapshots_path = ""  # Clear old snapshots
                            logger.info(f"File changed for video {video.id}, regenerating snapshots")
                        snapshot_paths = generate_snapshots(file_path, video.id, meta["duration"])
                        video.snapshots_path = ",".join(snapshot_paths)
                _ensure_mp4_faststart(file_path)
                updated += 1
            else:
                # Create new
                video = Video(
                    file_path=file_path,
                    file_name=filename,
                    file_size=meta["file_size"],
                    duration=meta["duration"],
                    width=meta["width"],
                    height=meta["height"],
                    video_codec=meta["video_codec"],
                    audio_codec=meta["audio_codec"],
                    format_name=meta["format_name"],
                    created_at=datetime.utcnow(),
                )
                db.add(video)
                db.flush()  # Get the ID
                video.thumbnail_path = generate_thumbnail(file_path, video.id)
                # Generate 8 snapshots
                if meta["duration"] > 0:
                    snapshot_paths = generate_snapshots(file_path, video.id, meta["duration"])
                    video.snapshots_path = ",".join(snapshot_paths)
                _ensure_mp4_faststart(file_path)
                added += 1

    # Remove videos whose files no longer exist
    removed = 0
    for old_path in existing_paths:
        if old_path not in scanned_paths and not os.path.exists(old_path):
            db.delete(existing_paths[old_path])
            removed += 1

    db.commit()
    return {"added": added, "updated": updated, "removed": removed, "skipped": skipped}
