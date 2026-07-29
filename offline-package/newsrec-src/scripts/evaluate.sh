#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> 评估推荐准确性"
python -m src.evaluate
