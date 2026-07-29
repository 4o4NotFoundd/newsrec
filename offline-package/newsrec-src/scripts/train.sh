#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> 训练推荐模型并保存产物"
python -m src.train
