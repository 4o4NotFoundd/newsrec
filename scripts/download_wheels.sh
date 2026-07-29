#!/usr/bin/env bash
# 在有网络的环境中执行，把依赖 wheel 下载到 wheels/ 目录，供离线服务器安装。
set -euo pipefail
cd "$(dirname "$0")/.."

WHEEL_DIR="wheels"
PY_VERSION="${PY_VERSION:-39}"
PLATFORM="${PLATFORM:-manylinux2014_x86_64}"

mkdir -p "$WHEEL_DIR"

echo "==> 下载 x86_64 / Python ${PY_VERSION} 平台 wheels 到 ${WHEEL_DIR}/"
pip download \
  -r requirements.txt \
  -d "$WHEEL_DIR" \
  --only-binary=:all: \
  --python-version "$PY_VERSION" \
  --platform "$PLATFORM" \
  --abi "cp${PY_VERSION}"

echo "==> 离线安装命令："
echo "   pip install --no-index --find-links ${WHEEL_DIR} -r requirements.txt"
