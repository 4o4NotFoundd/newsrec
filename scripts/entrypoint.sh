#!/usr/bin/env bash
set -euo pipefail

# 等待 PostgreSQL 就绪（最多 30 秒）
python - <<'PY'
import os, time
import psycopg2

url = os.environ.get("DATABASE_URL", "")
if not url.startswith("sqlite"):
    for i in range(30):
        try:
            psycopg2.connect(url)
            print("数据库已就绪")
            break
        except Exception as e:
            print(f"等待数据库... ({e})")
            time.sleep(1)
    else:
        raise SystemExit("无法连接到数据库")
PY

# 如果开启自动初始化且数据库为空，则生成数据
if [ "${AUTO_INIT_DATA:-0}" = "1" ]; then
    python - <<'PY'
import os
from src.database import get_connection
conn = get_connection()
try:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM behaviors")
    count = cur.fetchone()[0]
    if count == 0:
        print("数据库为空，自动生成行为数据...")
        os.system("python -m src.generate_data")
    else:
        print(f"数据库已有 {count} 条行为记录，跳过自动生成")
finally:
    conn.close()
PY
fi

# 若模型产物不存在则训练（方案 B 只保存新闻向量与热门兜底）
if [ ! -f models/news_vectors.pkl ]; then
    echo "==> 模型产物不存在，开始训练"
    python -m src.train
fi

exec "$@"
