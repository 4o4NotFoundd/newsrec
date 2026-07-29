#!/usr/bin/env bash
# 离线服务器环境检查脚本
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> Python 版本"
python3 --version

echo "==> pip 版本"
python3 -m pip --version

WHEEL_DIR="${WHEEL_DIR:-wheels}"

echo "==> wheels 文件列表 (${WHEEL_DIR})"
ls -1 "${WHEEL_DIR}/" | sort

echo "==> 检查 requirements 中所有包是否都有 wheel"
missing=0
while IFS= read -r line || [ -n "$line" ]; do
    # 跳过注释和空行
    line="$(echo "$line" | sed 's/#.*//' | tr -d ' ')"
    [ -z "$line" ] && continue
    pkg="${line%%==*}"
    ver="${line##*==}"
    pkg_normalized="$(echo "$pkg" | tr '-' '_')"
    if ! ls "${WHEEL_DIR}/" | grep -iE "^${pkg_normalized}-" | grep -E "(-${ver}-|-${ver}\.dist|-${ver}-py|==${ver})" >/dev/null 2>&1; then
        echo "  ❌ 缺少：$pkg==$ver"
        missing=1
    else
        echo "  ✅ $pkg==$ver"
    fi
done < requirements.txt

if [ "$missing" -eq 0 ]; then
    echo "==> 所有依赖 wheel 已就绪"
else
    echo "==> 存在缺失的依赖，请重新执行 download_wheels.sh"
    exit 1
fi

echo "==> 模型产物"
ls -1 models/

echo "==> 数据文件"
ls -1 data/
