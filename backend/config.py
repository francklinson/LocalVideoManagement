import os
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
THUMBNAIL_DIR = DATA_DIR / "thumbnails"
DB_PATH = DATA_DIR / "video_management.db"
SETTINGS_PATH = DATA_DIR / "settings.json"

DATA_DIR.mkdir(exist_ok=True)
THUMBNAIL_DIR.mkdir(exist_ok=True)

SUPPORTED_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
    ".webm", ".m4v", ".ts", ".rmvb", ".mpg", ".mpeg",
}
THUMBNAIL_SIZE = (320, 180)

# 大视频播放优化配置
STREAM_CHUNK_SIZE = 4 * 1024 * 1024        # 原生流传输块大小 4MB
HLS_SEGMENT_DURATION = 10                   # HLS 分片时长（秒）
HLS_FFMPEG_BUFSIZE = 1 * 1024 * 1024       # FFmpeg 管道缓冲 1MB
HLS_READ_CHUNK_SIZE = 512 * 1024            # FFmpeg 读取块 512KB
MAX_ACTIVE_FFMPEG_PROCESSES = 8             # 最大并发 FFmpeg 进程数


def load_settings() -> dict:
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"scan_directories": [], "theme": "dark"}


def save_settings(settings: dict):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
