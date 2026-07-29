#!/usr/bin/env bash
# 在一台有 Docker 且有网络的环境中构建 newsrec 镜像并导出为 tar
# 用法：
#   bash scripts/build_docker_image.sh
# 输出：
#   offline-package/newsrec-latest.tar
set -euo pipefail

cd "$(dirname "$0")/.."

VERSION="${VERSION:-latest}"
OUT_DIR="${OUT_DIR:-./offline-package}"
IMAGE_TAG="newsrec:${VERSION}"
TAR_FILE="${OUT_DIR}/newsrec-${VERSION}.tar"

mkdir -p "$OUT_DIR"

echo "==> 构建 Docker 镜像 ${IMAGE_TAG}"
docker build -t "$IMAGE_TAG" .

echo "==> 导出镜像到 ${TAR_FILE}"
docker save -o "$TAR_FILE" "$IMAGE_TAG"

echo "==> 镜像构建完成"
ls -lh "$TAR_FILE"
