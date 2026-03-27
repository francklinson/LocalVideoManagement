#!/bin/bash
# 本地视频管理系统 - 一键启动脚本

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
mkdir -p "$LOG_DIR"

# 启动后端
echo ">>> 启动后端服务 (端口 8000)..."
cd "$PROJECT_DIR"
python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# 启动前端
echo ">>> 启动前端服务 (端口 3000)..."
cd "$PROJECT_DIR/frontend"
npx vite --host 0.0.0.0 --port 3000 &
FRONTEND_PID=$!

echo ""
echo "=========================================="
echo "  本地视频管理系统已启动"
echo "  前端地址: http://localhost:3000"
echo "  后端 API: http://localhost:8000/docs"
echo "  按 Ctrl+C 停止所有服务"
echo "=========================================="
echo ""

cleanup() {
    echo ""
    echo ">>> 正在停止服务..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    exit 0
}

trap cleanup SIGINT SIGTERM
wait
