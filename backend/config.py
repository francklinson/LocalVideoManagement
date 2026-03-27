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
THUMBNAIL_SIZE_HD = (1280, 720)  # 高清缩略图尺寸

# 大视频播放优化配置
STREAM_CHUNK_SIZE = 8 * 1024 * 1024        # 原生流传输块大小 8MB（4K视频需要更大块）
HLS_SEGMENT_DURATION = 10                   # HLS 分片时长（秒），大文件动态缩短
HLS_FFMPEG_BUFSIZE = 16 * 1024 * 1024      # FFmpeg 管道缓冲 16MB（4K高码率适配）
HLS_READ_CHUNK_SIZE = 2 * 1024 * 1024       # FFmpeg 读取块 2MB（提升4K读取效率）
MAX_ACTIVE_FFMPEG_PROCESSES = 6             # 最大并发 FFmpeg 进程数（4K转码更耗资源，减少并发）
HLS_4K_SEGMENT_DURATION = 3                # 4K 视频分片时长（秒），更短分片降低延迟
HLS_KEYFRAME_INTERVAL = 1                  # 4K 视频关键帧间隔（秒），更频繁关键帧便于seek

# 4K视频专用优化配置
HLS_4K_FFMPEG_BUFSIZE = 32 * 1024 * 1024   # 4K视频专用缓冲区 32MB
HLS_4K_READ_CHUNK_SIZE = 4 * 1024 * 1024   # 4K视频读取块 4MB
MAX_4K_BITRATE = 80 * 1024 * 1024          # 4K视频最大码率限制 80Mbps
HIGH_BITRATE_THRESHOLD = 50 * 1024 * 1024  # 高码率阈值 50Mbps

# 超大视频(>10GB)专用优化配置
HLS_LARGE_FILE_THRESHOLD = 10 * 1024 * 1024 * 1024  # 10GB阈值
HLS_LARGE_SEGMENT_DURATION = 4                      # 超大视频分片时长 4秒（平衡seek速度和缓冲）
HLS_LARGE_MAX_BUFFER = 200 * 1024 * 1024           # 超大视频最大缓冲 200MB
HLS_LARGE_READ_CHUNK = 8 * 1024 * 1024             # 超大视频读取块 8MB



# 视频编码格式优化
HLS_VIDEO_CODECS = {
    "h264": "copy",      # H.264直接复制，无需转码
    "hevc": "copy",      # H.265/HEVC直接复制（现代浏览器支持）
    "h265": "copy",
    "vp9": "copy",       # VP9直接复制
    "av1": "copy",       # AV1直接复制
}

# 音频编码格式优化
HLS_AUDIO_CODECS = {
    "aac": "copy",       # AAC直接复制
    "mp3": "copy",       # MP3直接复制
    "opus": "copy",      # Opus直接复制
    "flac": "aac",       # FLAC转AAC保证兼容性
    "dts": "aac",        # DTS转AAC
    "ac3": "copy",       # AC3直接复制
    "eac3": "copy",      # E-AC3直接复制
}


def load_settings() -> dict:
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"scan_directories": [], "image_directories": [], "theme": "dark"}


def save_settings(settings: dict):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
