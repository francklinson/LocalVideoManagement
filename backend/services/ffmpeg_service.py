import asyncio
import hashlib
import json
import subprocess
import shutil
from pathlib import Path

from backend.config import THUMBNAIL_DIR, THUMBNAIL_SIZE, THUMBNAIL_SIZE_HD


def _get_video_dir(file_path: str) -> Path:
    """Get video-specific directory based on file path hash."""
    # Use file path hash to create unique directory
    path_hash = hashlib.md5(file_path.encode('utf-8')).hexdigest()[:16]
    return THUMBNAIL_DIR / path_hash


def _get_ffmpeg_cmd():
    """Find ffmpeg binary."""
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    if shutil.which("avconv"):
        return "avconv"
    return None


def _get_ffprobe_cmd():
    """Find ffprobe binary."""
    if shutil.which("ffprobe"):
        return "ffprobe"
    if shutil.which("avprobe"):
        return "avprobe"
    return None


def get_video_metadata(file_path: str) -> dict:
    """Extract video metadata using ffprobe."""
    cmd = _get_ffprobe_cmd()
    if not cmd:
        return {}
    probe = cmd.replace("ffmpeg", "ffprobe").replace("avconv", "avprobe")

    try:
        result = subprocess.run(
            [
                probe, "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", file_path,
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return {}

        data = json.loads(result.stdout)
        info = {
            "duration": float(data.get("format", {}).get("duration", 0)),
            "file_size": int(data.get("format", {}).get("size", 0)),
            "format_name": data.get("format", {}).get("format_name", ""),
            "video_codec": "",
            "audio_codec": "",
            "width": 0,
            "height": 0,
        }

        for stream in data.get("streams", []):
            codec_type = stream.get("codec_type", "")
            if codec_type == "video":
                info["video_codec"] = stream.get("codec_name", "")
                info["width"] = stream.get("width", 0)
                info["height"] = stream.get("height", 0)
            elif codec_type == "audio":
                info["audio_codec"] = stream.get("codec_name", "")

        return info
    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return {}


def generate_thumbnail(file_path: str, video_id: int, hd: bool = False) -> str:
    """Generate a thumbnail for a video. Returns the thumbnail file path."""
    cmd = _get_ffmpeg_cmd()
    if not cmd:
        return ""

    # Use file path hash as directory name to avoid ID reuse issues
    thumb_dir = _get_video_dir(file_path)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    # 根据是否高清选择文件名和尺寸
    if hd:
        thumb_path = thumb_dir / "poster_hd.jpg"
        size = THUMBNAIL_SIZE_HD
    else:
        thumb_path = thumb_dir / "poster.jpg"
        size = THUMBNAIL_SIZE
    
    if thumb_path.exists():
        return str(thumb_path)

    try:
        # Extract a frame at 5 seconds in
        result = subprocess.run(
            [
                cmd, "-y", "-ss", "5",
                "-i", file_path,
                "-vframes", "1",
                "-vf", f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=decrease,pad={size[0]}:{size[1]}:(ow-iw)/2:(oh-ih)/2",
                "-q:v", "2",
                str(thumb_path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0 and thumb_path.exists():
            return str(thumb_path)
    except (subprocess.TimeoutExpired, Exception):
        pass

    return ""


def is_ffmpeg_available() -> bool:
    return _get_ffmpeg_cmd() is not None


def generate_snapshots(file_path: str, video_id: int, duration: float) -> list:
    """Generate 8 snapshots for a video at different timestamps. Returns list of file paths."""
    import logging
    logger = logging.getLogger(__name__)
    
    cmd = _get_ffmpeg_cmd()
    if not cmd or duration <= 0:
        return []

    # Use file path hash as directory name to avoid ID reuse issues
    snapshots_dir = _get_video_dir(file_path) / "snapshots"
    snapshots_dir.mkdir(parents=True, exist_ok=True)

    snapshot_paths = []

    # Generate 8 timestamps evenly distributed
    for i in range(1, 9):
        time_point = (duration * i) / 9
        snapshot_path = snapshots_dir / f"snapshot_{i}.jpg"

        # Skip if already exists
        if snapshot_path.exists():
            snapshot_paths.append(str(snapshot_path))
            continue

        try:
            # 使用更快的seek方式：-ss在输入前（关键帧seek），然后再精确seek
            # 对于大文件/4K视频，这种方式快10-100倍
            seek_time = max(0, time_point - 2)  # 提前2秒开始，然后精确seek
            result = subprocess.run(
                [
                    cmd, "-y",
                    "-ss", str(seek_time),  # 快速seek到近似位置
                    "-i", file_path,
                    "-ss", str(2 if time_point >= 2 else time_point),  # 精确seek剩余时间
                    "-vframes", "1",
                    "-vf", "scale=480:-1:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2:black",
                    "-q:v", "2",
                    "-an", "-sn",  # 禁用音频和字幕
                    "-threads", "1",  # 单线程避免资源争抢
                    str(snapshot_path),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if result.returncode == 0 and snapshot_path.exists():
                snapshot_paths.append(str(snapshot_path))
            else:
                logger.warning(f"Failed to generate snapshot {i} for video {video_id}: {result.stderr[:200] if result.stderr else 'unknown'}")
                snapshot_paths.append("")
        except subprocess.TimeoutExpired:
            logger.warning(f"Timeout generating snapshot {i} for video {video_id}")
            snapshot_paths.append("")
        except Exception as e:
            logger.error(f"Exception generating snapshot {i} for video {video_id}: {e}")
            snapshot_paths.append("")

    return snapshot_paths
