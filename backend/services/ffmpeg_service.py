import asyncio
import json
import subprocess
import shutil
from pathlib import Path

from backend.config import THUMBNAIL_DIR, THUMBNAIL_SIZE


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


def generate_thumbnail(file_path: str, video_id: int) -> str:
    """Generate a thumbnail for a video. Returns the thumbnail file path."""
    cmd = _get_ffmpeg_cmd()
    if not cmd:
        return ""

    thumb_dir = THUMBNAIL_DIR / str(video_id)
    thumb_dir.mkdir(parents=True, exist_ok=True)
    thumb_path = thumb_dir / "poster.jpg"

    if thumb_path.exists():
        return str(thumb_path)

    try:
        # Extract a frame at 10% of the duration (or 5 seconds in)
        result = subprocess.run(
            [
                cmd, "-y", "-ss", "5",
                "-i", file_path,
                "-vframes", "1",
                "-vf", f"scale={THUMBNAIL_SIZE[0]}:{THUMBNAIL_SIZE[1]}:force_original_aspect_ratio=decrease,pad={THUMBNAIL_SIZE[0]}:{THUMBNAIL_SIZE[1]}:(ow-iw)/2:(oh-ih)/2",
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
