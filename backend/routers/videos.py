import asyncio
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from sqlalchemy.orm import Session, joinedload

from backend.config import (
    STREAM_CHUNK_SIZE, HLS_SEGMENT_DURATION, HLS_FFMPEG_BUFSIZE,
    HLS_READ_CHUNK_SIZE, MAX_ACTIVE_FFMPEG_PROCESSES,
    HLS_4K_SEGMENT_DURATION, HLS_KEYFRAME_INTERVAL,
    HLS_4K_FFMPEG_BUFSIZE, HLS_4K_READ_CHUNK_SIZE,
    HLS_VIDEO_CODECS, HLS_AUDIO_CODECS,
    HLS_LARGE_FILE_THRESHOLD, HLS_LARGE_SEGMENT_DURATION,
    HLS_LARGE_MAX_BUFFER, HLS_LARGE_READ_CHUNK,
)
from backend.database import get_db
from backend.models import Video, VideoTag
from backend.schemas import (
    VideoOut, VideoListOut,
    TagOut,
)
from backend.services.video_scanner import scan_directory
from backend.services.ffmpeg_service import generate_thumbnail

router = APIRouter(prefix="/api/videos", tags=["videos"])


# ─── 4K/高码率检测 ───
def _is_4k_video(video) -> bool:
    """判断是否为 4K 或高码率视频，需要特殊优化。"""
    if video.width and video.height:
        if video.width >= 3840 or video.height >= 2160:
            return True
    # 按文件大小估算：超过 4GB 的视频很可能是 4K 或高码率
    if video.file_size and video.file_size > 4 * 1024 * 1024 * 1024:
        return True
    return False


def _is_high_bitrate(video) -> bool:
    """判断是否为高码率视频（超过20Mbps）。"""
    if video.duration and video.duration > 0:
        # 估算码率: bits per second
        bitrate = (video.file_size or 0) * 8 / video.duration
        return bitrate > 20 * 1024 * 1024  # 20Mbps
    return False


def _is_large_file(video) -> bool:
    """判断是否为超大文件（超过10GB），需要特殊优化。"""
    return (video.file_size or 0) > HLS_LARGE_FILE_THRESHOLD


def _get_video_codec_option(video, force_transcode: bool = False, use_hw: bool = True, low_quality: bool = False) -> str:
    """获取视频编码选项，尽可能使用copy避免转码。

    Args:
        force_transcode: 是否强制转码（用于处理HEVC兼容性问题）
        use_hw: 是否使用硬件加速
        low_quality: 是否使用低质量以提升性能
    """
    if force_transcode or low_quality:
        # 优先使用硬件加速编码器
        if use_hw:
            # 检查可用的硬件编码器
            if shutil.which("ffmpeg"):
                # NVENC (NVIDIA)
                result = subprocess.run(
                    ["ffmpeg", "-hide_banner", "-encoders"],
                    capture_output=True, text=True
                )
                encoders = result.stdout
                if "h264_nvenc" in encoders:
                    return "h264_nvenc"
                if "h264_amf" in encoders:
                    return "h264_amf"
                if "h264_vaapi" in encoders:
                    return "h264_vaapi"
        return "libx264"
    codec = (video.video_codec or "").lower()
    return HLS_VIDEO_CODECS.get(codec, "copy")


def _get_audio_codec_option(video) -> str:
    """获取音频编码选项，尽可能使用copy避免转码。"""
    codec = (video.audio_codec or "").lower()
    return HLS_AUDIO_CODECS.get(codec, "aac")  # 默认转AAC保证兼容性


def _get_segment_duration(video) -> int:
    """根据视频特征动态返回分片时长。"""
    # 超大文件使用中等分片，平衡seek速度和缓冲
    if _is_large_file(video):
        return HLS_LARGE_SEGMENT_DURATION
    if _is_4k_video(video):
        return HLS_4K_SEGMENT_DURATION
    if _is_high_bitrate(video):
        return 6  # 高码率视频使用适中分片
    file_size_gb = (video.file_size or 0) / (1024 * 1024 * 1024)
    if file_size_gb > 8:
        return 8
    if file_size_gb > 2:
        return 10
    return HLS_SEGMENT_DURATION


def _get_ffmpeg_buffer_size(video) -> int:
    """根据视频类型返回适当的缓冲区大小。"""
    if _is_large_file(video):
        return HLS_LARGE_MAX_BUFFER
    if _is_4k_video(video):
        return HLS_4K_FFMPEG_BUFSIZE
    return HLS_FFMPEG_BUFSIZE


def _get_read_chunk_size(video) -> int:
    """根据视频类型返回适当的读取块大小。"""
    if _is_large_file(video):
        return HLS_LARGE_READ_CHUNK
    if _is_4k_video(video):
        return HLS_4K_READ_CHUNK_SIZE
    return HLS_READ_CHUNK_SIZE


# ─── HLS 分片内存缓存（热门分片复用，避免重复转码） ───
_segment_cache: OrderedDict[str, bytes] = OrderedDict()
_segment_cache_lock = threading.Lock()
SEGMENT_CACHE_MAX_ITEMS = 48  # 最多缓存 48 个分片（4K分片更小，可以增加数量）
SEGMENT_CACHE_MAX_BYTES = 4 * 1024 * 1024 * 1024  # 最多缓存 4GB（支持4K视频）

# 分片访问统计（用于缓存淘汰策略优化）
_segment_access_stats: dict[str, int] = {}
_segment_stats_lock = threading.Lock()


def _clear_segment_cache():
    """清除所有缓存的分片。"""
    with _segment_cache_lock:
        _segment_cache.clear()
    with _segment_stats_lock:
        _segment_access_stats.clear()


def _get_cached_segment(key: str) -> bytes | None:
    with _segment_cache_lock:
        if key in _segment_cache:
            _segment_cache.move_to_end(key)
            # 更新访问统计
            with _segment_stats_lock:
                _segment_access_stats[key] = _segment_access_stats.get(key, 0) + 1
            return _segment_cache[key]
    return None


def _set_cached_segment(key: str, data: bytes):
    with _segment_cache_lock:
        data_size = len(data)

        # 如果单个分片超过1GB，不缓存（通常是整视频）
        if data_size > 1024 * 1024 * 1024:
            return

        # 超过总大小限制时，使用LFU+LRU混合淘汰策略
        total = sum(len(v) for v in _segment_cache.values())

        while _segment_cache and (total + data_size > SEGMENT_CACHE_MAX_BYTES or
                                   len(_segment_cache) >= SEGMENT_CACHE_MAX_ITEMS):
            # 优先淘汰访问次数最少的（LFU），相同则淘汰最旧的（LRU）
            with _segment_stats_lock:
                min_access_count = float('inf')
                oldest_key = None
                for k in _segment_cache:
                    access_count = _segment_access_stats.get(k, 0)
                    if access_count < min_access_count:
                        min_access_count = access_count
                        oldest_key = k

                if oldest_key:
                    # 删除选中的key
                    old_data = _segment_cache.pop(oldest_key)
                    total -= len(old_data)
                    _segment_access_stats.pop(oldest_key, None)
                else:
                    # 回退到简单LRU
                    _, old_data = _segment_cache.popitem(last=False)
                    total -= len(old_data)

        _segment_cache[key] = data
        # 初始化访问计数
        with _segment_stats_lock:
            _segment_access_stats[key] = 0


@router.get("", response_model=VideoListOut)
def list_videos(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    tag_id: Optional[int] = Query(None),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    db: Session = Depends(get_db),
):
    query = db.query(Video).options(joinedload(Video.tags))

    if search:
        query = query.filter(Video.file_name.ilike(f"%{search}%"))
    if tag_id is not None:
        query = query.join(VideoTag).filter(VideoTag.tag_id == tag_id)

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
        .options(joinedload(Video.tags))
        .order_by(Video.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_video_to_out(v) for v in videos]


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int, db: Session = Depends(get_db)):
    video = (
        db.query(Video)
        .options(joinedload(Video.tags))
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
    from backend.models import Video
    settings = load_settings()
    directories = settings.get("scan_directories", [])

    # 如果目录为空，清除所有视频数据
    if not directories:
        # 删除所有视频记录
        all_videos = db.query(Video).all()
        for video in all_videos:
            db.delete(video)
        db.commit()
        return {"added": 0, "updated": 0, "removed": len(all_videos), "skipped": 0}

    total = {"added": 0, "updated": 0, "removed": 0, "skipped": 0}
    scanned_video_ids = set()
    
    for d in directories:
        result = scan_directory(d, db)
        for key in total:
            total[key] += result.get(key, 0)
        # 收集本次扫描到的视频ID
        from pathlib import Path
        dir_path = Path(d)
        if dir_path.exists() and dir_path.is_dir():
            videos_in_dir = db.query(Video).filter(Video.file_path.like(f"{d}%")).all()
            for v in videos_in_dir:
                scanned_video_ids.add(v.id)
    
    # 清理不在当前配置目录下的视频记录
    all_videos = db.query(Video).all()
    orphaned_removed = 0
    for video in all_videos:
        if video.id not in scanned_video_ids:
            # 检查该视频是否属于当前配置的任何一个目录
            is_in_configured_dirs = any(
                video.file_path.startswith(d) for d in directories
            )
            if not is_in_configured_dirs:
                db.delete(video)
                orphaned_removed += 1
    
    if orphaned_removed > 0:
        db.commit()
        total["removed"] += orphaned_removed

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
def hls_playlist(
    video_id: int,
    transcode: bool = Query(False, description="强制转码为H.264以解决兼容性问题"),
    db: Session = Depends(get_db)
):
    """生成 HLS m3u8 播放列表，根据视频特征动态调整分片时长。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    duration = video.duration or 0
    if duration <= 0:
        raise HTTPException(500, "视频时长未知")

    segment_duration = _get_segment_duration(video)
    total_segments = int(duration / segment_duration) + 1

    transcode_param = "1" if transcode else "0"
    init_uri = f"init.mp4?transcode={transcode_param}"
    seg_prefix = "segment/"
    seg_suffix = f".m4s?transcode={transcode_param}"

    lines = ["#EXTM3U", "#EXT-X-VERSION:3", f"#EXT-X-TARGETDURATION:{segment_duration}"]
    lines.append("#EXT-X-PLAYLIST-TYPE:VOD")
    lines.append(f"#EXT-X-MAP:URI=\"{init_uri}\"")  # 使用 fMP4 初始化片段
    for i in range(total_segments):
        seg_start = i * segment_duration
        seg_len = min(segment_duration, duration - seg_start)
        if seg_len <= 0:
            break
        lines.append(f"#EXTINF:{seg_len:.3f},")
        lines.append(f"{seg_prefix}{seg_start}{seg_suffix}")
    lines.append("#EXT-X-ENDLIST")

    content = "\n".join(lines) + "\n"
    return PlainTextResponse(
        content=content,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache"},
    )





@router.get("/{video_id}/hls/init.mp4")
def hls_init_segment(
    video_id: int,
    transcode: bool = Query(False, description="强制转码为H.264以解决HEVC兼容性问题"),
    db: Session = Depends(get_db)
):
    """生成 fMP4 初始化片段（moov + track info），可缓存复用。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise HTTPException(500, "FFmpeg 未安装")

    # init 片段可缓存
    cache_key = f"init:{video_id}:{'tc' if transcode else 'copy'}"
    cached = _get_cached_segment(cache_key)
    if cached:
        return Response(
            content=cached,
            media_type="video/mp4",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    # 智能选择编码方式 - 默认使用copy保持原画质
    low_quality = quality == "low"
    video_codec = _get_video_codec_option(video, force_transcode=transcode, low_quality=low_quality)
    audio_codec = _get_audio_codec_option(video)

    # 构建FFmpeg命令
    cmd = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error",
        "-analyzeduration", "20M", "-probesize", "20M",
        "-i", video.file_path,
        "-t", "0",  # 只生成初始化数据，不包含媒体数据
        "-c:v", video_codec,
        "-c:a", audio_codec,
        "-pix_fmt", "yuv420p",
        "-movflags", "frag_keyframe+empty_moov+default_base_moof",
        "-f", "mp4",
        "pipe:1",
    ]

    # 添加转码参数 - 仅当强制转码时
    if transcode:
        idx = cmd.index("-c:v")

        # 高画质编码参数
        if video_codec == "libx264":
            cmd.insert(idx + 2, "-preset")
            cmd.insert(idx + 3, "medium")
            cmd.insert(idx + 4, "-crf")
            cmd.insert(idx + 5, "18")
            cmd.insert(idx + 6, "-profile:v")
            cmd.insert(idx + 7, "high")
            cmd.insert(idx + 8, "-level")
            cmd.insert(idx + 9, "4.1")
        elif video_codec == "h264_nvenc":
            cmd.insert(idx + 2, "-preset")
            cmd.insert(idx + 3, "p4")
            cmd.insert(idx + 4, "-profile:v")
            cmd.insert(idx + 5, "high")
        elif video_codec == "h264_amf":
            cmd.insert(idx + 2, "-quality")
            cmd.insert(idx + 3, "quality")

    process = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=HLS_FFMPEG_BUFSIZE,
    )

    # 读取完整输出
    stdout, stderr = process.communicate(timeout=30)

    if process.returncode != 0:
        logger.error(f"FFmpeg init generation failed: {stderr.decode()[:500]}")
        raise HTTPException(500, "初始化片段生成失败")

    init_bytes = stdout

    # 验证生成的数据是否有效
    if len(init_bytes) < 100:
        logger.error(f"Init segment too small: {len(init_bytes)} bytes")
        raise HTTPException(500, "初始化片段数据异常")

    _set_cached_segment(cache_key, init_bytes)

    return Response(
        content=init_bytes,
        media_type="video/mp4",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/{video_id}/hls/segment/{start_time}.m4s")
def hls_segment(
    video_id: int,
    start_time: int,
    transcode: bool = Query(False, description="强制转码为H.264以解决HEVC兼容性问题"),
    quality: str = Query("auto", description="视频质量: auto, low"),
    db: Session = Depends(get_db)
):
    """用 FFmpeg 生成指定时间段的 fMP4 分片，针对4K/30GB大文件优化。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise HTTPException(500, "FFmpeg 未安装")

    # 检查缓存
    cache_key = f"seg:{video_id}:{start_time}:{'tc' if transcode else 'copy'}"
    cached = _get_cached_segment(cache_key)
    if cached:
        return Response(
            content=cached,
            media_type="video/mp4",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    # 清理该视频+时间的旧分片进程
    proc_key = f"{video_id}:{start_time}"
    _cleanup_old_process(proc_key)

    # 淘汰多余进程
    _evict_excess_processes()

    segment_duration = _get_segment_duration(video)
    file_size = os.path.getsize(video.file_path)
    is_4k = _is_4k_video(video)
    is_large = _is_large_file(video)

    # 超大文件/4K使用更大的探测参数
    if is_large or file_size > 10 * 1024 * 1024 * 1024:
        analyzeduration = "100M"
        probesize = "100M"
    elif is_4k or file_size > 5 * 1024 * 1024 * 1024:
        analyzeduration = "50M"
        probesize = "50M"
    elif file_size > 2 * 1024 * 1024 * 1024:
        analyzeduration = "20M"
        probesize = "20M"
    else:
        analyzeduration = "10M"
        probesize = "10M"

    # 智能选择编码方式 - 默认使用copy保持原画质
    low_quality = quality == "low"
    video_codec = _get_video_codec_option(video, force_transcode=transcode, low_quality=low_quality)
    audio_codec = _get_audio_codec_option(video)

    # 计算seek位置
    seek_time = max(0, start_time)

    # 超大文件和4K视频使用快速seek策略，牺牲精度换取速度
    use_fast_seek = is_large or is_4k or file_size > 5 * 1024 * 1024 * 1024

    # 构建基础命令
    cmd = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error",
        "-analyzeduration", analyzeduration,
        "-probesize", probesize,
        "-fflags", "+genpts+discardcorrupt+igndts+fastseek",
    ]

    # 超大文件优化：禁用非必要分析
    if is_large:
        cmd.extend(["-flags", "+low_delay"])

    # 快速seek模式：-ss 在 -i 之前
    if use_fast_seek:
        cmd.extend(["-ss", str(seek_time)])

    cmd.extend(["-i", video.file_path])

    # 精确seek模式：-ss 在 -i 之后
    if not use_fast_seek:
        cmd.extend(["-ss", str(seek_time)])

    cmd.extend([
        "-t", str(segment_duration),
        "-c:v", video_codec,
        "-c:a", audio_codec,
        "-avoid_negative_ts", "make_zero",
        "-movflags", "frag_keyframe+empty_moov+default_base_moof+faststart",
        "-f", "mp4",
        "-flush_packets", "1",
        "pipe:1",
    ])

    # 优先使用copy模式保持原画质，仅在必要时转码
    if transcode:
        # 强制转码模式（用于不兼容的编码格式）
        idx = cmd.index("-c:v")

        # 保持原始分辨率，不降级
        # 编码器特定参数 - 保持画质优先
        if video_codec == "libx264":
            cmd.insert(idx + 2, "-preset")
            cmd.insert(idx + 3, "medium")  # 平衡编码速度和画质
            cmd.insert(idx + 4, "-crf")
            cmd.insert(idx + 5, "18")  # 高画质，低压缩
            cmd.insert(idx + 6, "-profile:v")
            cmd.insert(idx + 7, "high")
            cmd.insert(idx + 8, "-level")
            cmd.insert(idx + 9, "4.1")
        elif video_codec == "h264_nvenc":
            cmd.insert(idx + 2, "-preset")
            cmd.insert(idx + 3, "p4")  # 质量预设
            cmd.insert(idx + 4, "-profile:v")
            cmd.insert(idx + 5, "high")
            cmd.insert(idx + 6, "-rc")
            cmd.insert(idx + 7, "vbr")
            cmd.insert(idx + 8, "-cq")
            cmd.insert(idx + 9, "20")  # 质量模式
        elif video_codec == "h264_amf":
            cmd.insert(idx + 2, "-usage")
            cmd.insert(idx + 3, "transcoding")
            cmd.insert(idx + 4, "-quality")
            cmd.insert(idx + 5, "quality")
            cmd.insert(idx + 6, "-rc")
            cmd.insert(idx + 7, "vbr")

        # 通用参数
        idx = cmd.index("-c:v")
        cmd.insert(idx + 2, "-pix_fmt")
        cmd.insert(idx + 3, "yuv420p")

    # 音频转码参数
    if audio_codec != "copy":
        idx = cmd.index("-c:a")
        cmd.insert(idx + 2, "-af")
        cmd.insert(idx + 3, "aresample=async=1:min_hard_comp=0.100000:first_pts=0")

    # 4K/超大文件使用多线程
    if is_4k or is_large:
        cmd.insert(1, "-threads")
        cmd.insert(2, "0")

    # 使用动态缓冲区大小
    bufsize = _get_ffmpeg_buffer_size(video)

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=bufsize,
    )

    with _processes_lock:
        _active_processes[proc_key] = process

    # 流式输出并缓存
    def iter_segment():
        chunks = []
        total_size = 0
        chunk_size = _get_read_chunk_size(video)
        # 超大文件允许更大缓存
        max_cache_size = 800 * 1024 * 1024 if is_large else (400 * 1024 * 1024 if is_4k else 200 * 1024 * 1024)

        try:
            while True:
                chunk = process.stdout.read(chunk_size)
                if not chunk:
                    break
                chunks.append(chunk)
                total_size += len(chunk)
                yield chunk
        finally:
            with _processes_lock:
                _active_processes.pop(proc_key, None)
            if process.poll() is None:
                process.kill()
                process.wait()
            # 缓存分片
            if total_size < max_cache_size:
                _set_cached_segment(cache_key, b"".join(chunks))

    return StreamingResponse(
        iter_segment(),
        media_type="video/mp4",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/{video_id}/thumbnail")
def get_thumbnail(
    video_id: int,
    hd: bool = Query(False, description="是否返回高清缩略图"),
    db: Session = Depends(get_db)
):
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")

    # 确保普通缩略图存在
    if not video.thumbnail_path or not os.path.exists(video.thumbnail_path):
        video.thumbnail_path = generate_thumbnail(video.file_path, video.id)
        db.commit()
        if not video.thumbnail_path:
            raise HTTPException(404, "无法生成缩略图")

    if hd:
        # 高清缩略图路径
        thumb_dir = Path(video.thumbnail_path).parent
        hd_path = thumb_dir / "poster_hd.jpg"
        if not hd_path.exists():
            # 生成高清缩略图
            generate_thumbnail(video.file_path, video.id, hd=True)
        if hd_path.exists():
            return FileResponse(str(hd_path), media_type="image/jpeg")
        # 如果高清生成失败，回退到普通缩略图

    return FileResponse(video.thumbnail_path, media_type="image/jpeg")


@router.get("/{video_id}/snapshot")
def get_snapshot(
    video_id: int,
    time: int = Query(0, description="快照时间点（秒）"),
    db: Session = Depends(get_db)
):
    """生成指定时间点的视频快照。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise HTTPException(500, "FFmpeg 未安装")

    # 使用内存生成快照
    # 使用输出seek模式(-ss在-i之后)获取更精确的帧，但对于大时间戳会很慢
    # 先尝试快速定位，如果失败则回退到精确模式
    try:
        # 计算关键帧附近的时间点，减少黑帧概率
        duration = video.duration or 0
        if duration > 0:
            # 确保时间在有效范围内，并稍微提前一点定位到关键帧
            safe_time = max(0, min(time, duration - 1))
        else:
            safe_time = max(0, time)

        cmd = [
            ffmpeg_bin, "-hide_banner", "-loglevel", "error",
            "-ss", str(safe_time),
            "-i", video.file_path,
            "-vframes", "1",
            "-vf", "scale=480:-1:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2:black",
            "-f", "image2",
            "-q:v", "2",
            "-an",  # 禁用音频
            "pipe:1",
        ]

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        stdout, stderr = process.communicate(timeout=30)

        if process.returncode != 0:
            logger.error(f"Snapshot generation failed: {stderr.decode()[:200]}")
            raise HTTPException(500, "快照生成失败")

        return Response(
            content=stdout,
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    except subprocess.TimeoutExpired:
        process.kill()
        raise HTTPException(500, "快照生成超时")
    except Exception as e:
        logger.error(f"Snapshot error: {e}")
        raise HTTPException(500, f"快照生成错误: {str(e)}")


@router.get("/{video_id}/snapshot/{snapshot_index}")
def get_pre_generated_snapshot(
    video_id: int,
    snapshot_index: int,
    db: Session = Depends(get_db)
):
    """获取预生成的快照图片（索引 1-8）。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    
    if not video.snapshots_path:
        raise HTTPException(404, "快照未生成")
    
    snapshot_paths = video.snapshots_path.split(",")
    if snapshot_index < 1 or snapshot_index > len(snapshot_paths):
        raise HTTPException(404, "快照索引无效")
    
    snapshot_path = snapshot_paths[snapshot_index - 1]
    if not snapshot_path or not os.path.exists(snapshot_path):
        raise HTTPException(404, "快照文件不存在")
    
    return FileResponse(
        snapshot_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"}  # 缓存24小时
    )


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


@router.post("/{video_id}/refresh-snapshots")
def refresh_snapshots(video_id: int, db: Session = Depends(get_db)):
    """强制重新生成视频快照。"""
    from backend.services.ffmpeg_service import generate_snapshots
    
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")
    
    if video.duration <= 0:
        raise HTTPException(400, "视频时长无效")
    
    # 重新生成快照
    snapshot_paths = generate_snapshots(video.file_path, video.id, video.duration)
    video.snapshots_path = ",".join(snapshot_paths)
    db.commit()
    
    return {
        "message": "快照已刷新",
        "snapshot_count": len([p for p in snapshot_paths if p])
    }


@router.get("/{video_id}/play-external")
def play_external(video_id: int, db: Session = Depends(get_db)):
    """返回视频文件路径，供外部播放器使用。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    # 生成 M3U 播放列表文件
    import urllib.parse
    file_name = os.path.basename(video.file_path)
    file_url = urllib.parse.urljoin('file://', urllib.parse.quote(video.file_path))

    m3u_content = f"#EXTM3U\n#EXTINF:-1,{file_name}\n{file_url}\n"

    return PlainTextResponse(
        content=m3u_content,
        media_type="audio/x-mpegurl",
        headers={
            "Content-Disposition": f'attachment; filename="{video.id}.m3u"',
            "X-Video-Path": video.file_path,
        },
    )


@router.post("/{video_id}/play-local")
def play_local(video_id: int, db: Session = Depends(get_db)):
    """直接调用系统播放器播放视频。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")
    if not os.path.exists(video.file_path):
        raise HTTPException(404, "视频文件不存在")

    file_path = video.file_path

    # 尝试使用不同的播放器
    players = [
        # Linux
        ["xdg-open", file_path],
        ["vlc", file_path],
        ["mpv", file_path],
        ["totem", file_path],
        # macOS
        ["open", file_path],
        # Windows (如果运行在WSL中)
        ["cmd.exe", "/c", "start", "", file_path],
    ]

    import subprocess
    import shutil

    for player_cmd in players:
        player_name = player_cmd[0]
        if shutil.which(player_name):
            try:
                # 使用 Popen 异步启动，不等待返回
                subprocess.Popen(
                    player_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,  # 脱离父进程
                )
                return {
                    "success": True,
                    "player": player_name,
                    "file": os.path.basename(file_path),
                }
            except Exception as e:
                logger.error(f"Failed to start player {player_name}: {e}")
                continue

    raise HTTPException(500, "无法找到可用的系统播放器")


@router.get("/{video_id}/stats")
def get_video_stats(video_id: int, db: Session = Depends(get_db)):
    """获取视频播放统计信息（缓存命中率、转码状态等）。"""
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(404, "视频不存在")

    is_4k = _is_4k_video(video)
    segment_duration = _get_segment_duration(video)
    estimated_segments = int((video.duration or 0) / segment_duration) + 1

    # 计算缓存命中率
    video_cache_keys = [k for k in _segment_cache.keys() if k.startswith(f"seg:{video_id}:")]
    cache_hit_count = 0
    with _segment_stats_lock:
        cache_hit_count = sum(_segment_access_stats.get(k, 0) for k in video_cache_keys)

    return {
        "video_id": video_id,
        "is_4k": is_4k,
        "is_high_bitrate": _is_high_bitrate(video),
        "segment_duration": segment_duration,
        "estimated_segments": estimated_segments,
        "cached_segments": len(video_cache_keys),
        "cache_hit_count": cache_hit_count,
        "video_codec": video.video_codec,
        "audio_codec": video.audio_codec,
        "recommended_player": "hls" if is_4k else "auto",
    }


@router.post("/cache/clear")
def clear_video_cache():
    """清除所有视频分片缓存。"""
    _clear_segment_cache()
    return {"message": "视频缓存已清除"}


def _video_to_out(video: Video) -> VideoOut:
    # Parse snapshots paths into URLs
    snapshots = []
    if video.snapshots_path:
        paths = video.snapshots_path.split(",")
        valid_index = 1
        for path in paths:
            if path and os.path.exists(path):
                snapshots.append(f"/api/videos/{video.id}/snapshot/{valid_index}")
                valid_index += 1
    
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
        snapshots=snapshots,
        created_at=video.created_at,
        tags=[TagOut(id=t.id, name=t.name, color=t.color) for t in video.tags],
    )
