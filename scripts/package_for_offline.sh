#!/usr/bin/env bash
# 在有网络的环境中一键打包离线部署所需材料
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${VERSION:-latest}"
OUT_DIR="${OUT_DIR:-./offline-package}"
mkdir -p "$OUT_DIR"

echo "==> 1/3 构建 Docker 镜像"
docker build -t "newsrec:${VERSION}" .

echo "==> 2/3 导出镜像"
docker save -o "${OUT_DIR}/newsrec-${VERSION}.tar" "newsrec:${VERSION}"

echo "==> 3/3 下载离线 wheels"
bash scripts/download_wheels.sh

# 复制源码与编排文件到离线包目录，排除数据/模型/缓存
echo "==> 复制部署文件"
rsync -av \
  --exclude='.git' \
  --exclude='venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.git' \
  --exclude='venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='wheels' \
  . "${OUT_DIR}/newsrec-src/"

# 把 wheels 也放进离线包
mv wheels "${OUT_DIR}/wheels" 2>/dev/null || true

echo "==> 离线包已生成：${OUT_DIR}"
echo "    镜像：${OUT_DIR}/newsrec-${VERSION}.tar"
echo "    源码：${OUT_DIR}/newsrec-src/"
echo "    wheels：${OUT_DIR}/wheels/"
