#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> 生成 1000 条用户行为数据并写入数据库"
python -m src.generate_data
