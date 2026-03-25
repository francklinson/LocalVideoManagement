import os
import time
import resource
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import init_db
from backend.routers import videos, categories, tags, history, stats, settings

app = FastAPI(title="本地视频管理系统", version="1.0.0")

# 记录启动时间，用于计算 uptime
_start_time = time.monotonic()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(videos.router)
app.include_router(categories.router)
app.include_router(tags.router)
app.include_router(history.router)
app.include_router(stats.router)
app.include_router(settings.router)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api")
def root():
    return {"message": "本地视频管理系统 API", "version": "1.0.0"}


@app.get("/api/health")
def health_check():
    """基础健康检查，用于负载均衡 / 容器探针。"""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/health/detail")
def health_detail():
    """详细服务运行状态监测。"""
    from backend.routers.videos import _active_processes
    from backend.database import DB_PATH
    import sqlite3

    uptime = time.monotonic() - _start_time
    pid = os.getpid()

    # 进程资源占用
    try:
        ru = resource.getrusage(resource.RUSAGE_SELF)
        mem_mb = ru.ru_maxrss / 1024  # Linux: ru_maxrss 单位为 KB
        cpu_user = ru.ru_utime
        cpu_sys = ru.ru_stime
    except Exception:
        mem_mb = 0
        cpu_user = 0
        cpu_sys = 0

    # FFmpeg 活跃进程数
    active_ffmpeg = 0
    ffmpeg_list = []
    try:
        for key, proc in _active_processes.items():
            if proc.poll() is None:
                active_ffmpeg += 1
                ffmpeg_list.append(key)
    except Exception:
        pass

    # 数据库状态
    db_size_mb = 0
    db_ok = False
    try:
        db_size_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
        conn = sqlite3.connect(str(DB_PATH))
        conn.execute("SELECT 1")
        conn.close()
        db_ok = True
    except Exception:
        pass

    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "uptime_seconds": round(uptime, 1),
        "process": {
            "pid": pid,
            "memory_max_mb": round(mem_mb, 1),
            "cpu_user_seconds": round(cpu_user, 2),
            "cpu_sys_seconds": round(cpu_sys, 2),
        },
        "ffmpeg": {
            "active_count": active_ffmpeg,
            "max_limit": 8,
            "active_tasks": ffmpeg_list,
        },
        "database": {
            "ok": db_ok,
            "size_mb": round(db_size_mb, 2),
            "path": str(DB_PATH),
        },
    }
