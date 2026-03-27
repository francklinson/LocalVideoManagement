#!/bin/bash
# 本地视频管理系统 - 重启服务脚本

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
mkdir -p "$LOG_DIR"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

# 停止旧进程
echo ">>> 正在停止旧服务..."
pkill -f "uvicorn backend.main:app" 2>/dev/null
pkill -f "vite --host 0.0.0.0 --port 3000" 2>/dev/null
sleep 1
echo "    旧服务已停止"

# 启动后端
echo ">>> 启动后端服务 (端口 8000)..."
cd "$PROJECT_DIR/backend"
export PYTHONPATH="$PROJECT_DIR"
nohup python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload > "$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!

# 启动前端
echo ">>> 启动前端服务 (端口 3000)..."
cd "$PROJECT_DIR/frontend"
nohup npx vite --host 0.0.0.0 --port 3000 > "$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!

# 等待服务就绪
echo ">>> 等待服务启动..."
MAX_RETRY=15
RETRY=0
OK=0

while [ $RETRY -lt $MAX_RETRY ]; do
    BACKEND_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/health 2>/dev/null)
    FRONTEND_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 2>/dev/null)

    if [ "$BACKEND_STATUS" = "200" ] && [ "$FRONTEND_STATUS" = "200" ]; then
        OK=1
        break
    fi
    sleep 1
    RETRY=$((RETRY + 1))
    echo -n "."
done
echo ""

if [ $OK -eq 1 ]; then
    echo ""
    echo "=========================================="
    echo "  服务已成功重启"
    echo "  前端地址: http://localhost:3000"
    echo "  后端 API: http://localhost:8000/docs"
    echo "  健康检查: http://localhost:8000/api/health"
    echo ""
    echo "  后端日志: logs/backend.log"
    echo "  前端日志: logs/frontend.log"
    echo "=========================================="
else
    echo ""
    echo "!!! 服务启动异常，请检查日志："
    echo "    后端: logs/backend.log"
    echo "    前端: logs/frontend.log"
fi
