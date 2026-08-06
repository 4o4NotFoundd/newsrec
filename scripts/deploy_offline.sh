#!/usr/bin/env bash
# 离线服务器一键部署脚本（非 Docker 方式）
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> 检查 Python 版本"
python3 --version

echo "==> 创建虚拟环境"
python3 -m venv venv
source venv/bin/activate

echo "==> 离线安装依赖"
pip install --no-index --find-links wheels -r requirements.txt

echo "==> 创建必要目录"
mkdir -p data models

echo "==> 初始化数据库（若为空）"
if [ "${AUTO_INIT_DATA:-0}" = "1" ]; then
    python - <<'PY'
import os
from src.database import get_connection

action_url = os.environ.get("ACTION_DATABASE_URL", "")
if action_url:
    conn = get_connection(action_url)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM action")
        count = cur.fetchone()[0]
        if count == 0:
            print("action 表为空，自动生成行为数据...")
            os.system("python -m src.generate_data")
        else:
            print(f"action 表已有 {count} 条记录，跳过自动生成")
    finally:
        conn.close()
PY
fi

echo "==> 检查模型产物"
if [ ! -f models/news_vectors.pkl ]; then
    echo "模型产物不存在，开始训练"
    python -m src.train
else
    echo "模型产物已存在"
fi

echo "==> 启动推荐 API"
PORT="${PORT:-5000}"
gunicorn -w 2 -b "0.0.0.0:${PORT}" --timeout 60 src.api:app
