#!/usr/bin/env bash
# 离线服务器启动 API（依赖已安装、数据已准备）
set -euo pipefail

cd "$(dirname "$0")/.."

source venv/bin/activate
PORT="${PORT:-5000}"

echo "==> 启动推荐 API，端口 ${PORT}"
exec gunicorn -w 2 -b "0.0.0.0:${PORT}" --timeout 60 src.api:app
