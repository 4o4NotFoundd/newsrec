#!/usr/bin/env bash
set -euo pipefail

# 解析数据库连接信息，创建数据库（如果不存在）
ensure_database() {
    local url="$1"
    local dbname="$2"
    python - <<PY
import os, re, sys
url = os.environ.get("TEMP_URL", "")
# 提取用户名密码和主连接信息
m = re.match(r"postgresql://([^:]+):([^@]+)@([^:/]+)(?::(\d+))?/([^/]+)", url)
if not m:
    sys.exit(f"无法解析数据库 URL: {url}")
user, password, host, port, default_db = m.groups()
port = port or "5432"
print(f"user={user} password={password} host={host} port={port} default_db={default_db} target_db={os.environ.get('TARGET_DB', '')}")
PY
}

# 等待 PostgreSQL 就绪（最多 30 秒）
python - <<'PY'
import os, time, psycopg2

product_url = os.environ.get("PRODUCT_DATABASE_URL", "")
action_url = os.environ.get("ACTION_DATABASE_URL", "")
urls = [u for u in (product_url, action_url) if u and not u.startswith("sqlite")]

for url in urls:
    for i in range(30):
        try:
            psycopg2.connect(url)
            print(f"数据库已就绪: {url[:url.rfind('@')+1]}...")
            break
        except Exception as e:
            print(f"等待数据库... {url[:url.rfind('@')+1]}... ({e})")
            time.sleep(1)
    else:
        raise SystemExit(f"无法连接到数据库: {url}")
PY

# 如果是 PG 且需要创建数据库
python - <<'PY'
import os, re, psycopg2
from urllib.parse import urlparse

def create_db_if_not_exists(url, target_db):
    parsed = urlparse(url)
    if "sqlite" in parsed.scheme:
        return
    base_url = url.rsplit("/", 1)[0] + "/postgres"
    conn = psycopg2.connect(base_url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (target_db,))
    if not cur.fetchone():
        print(f"创建数据库: {target_db}")
        cur.execute(f"CREATE DATABASE {target_db}")
    else:
        print(f"数据库已存在: {target_db}")
    cur.close()
    conn.close()

product_url = os.environ.get("PRODUCT_DATABASE_URL", "")
action_url = os.environ.get("ACTION_DATABASE_URL", "")

for url, target in [(product_url, "newsrec_a"), (action_url, "newsrec_b")]:
    if url and not url.startswith("sqlite"):
        create_db_if_not_exists(url, target)
PY

# 建表
python - <<'PY'
import os
from src.database import get_connection

product_url = os.environ.get("PRODUCT_DATABASE_URL", "")
action_url = os.environ.get("ACTION_DATABASE_URL", "")

# product 库建表
if product_url:
    print("初始化 product 库...")
    conn = get_connection(product_url)
    try:
        cur = conn.cursor()
        with open("scripts/init_product_db.sql", "r") as f:
            cur.execute(f.read())
        conn.commit()
    finally:
        conn.close()

# action 库建表
if action_url:
    print("初始化 action 库...")
    conn = get_connection(action_url)
    try:
        cur = conn.cursor()
        with open("scripts/init_action_db.sql", "r") as f:
            cur.execute(f.read())
        conn.commit()
    finally:
        conn.close()
PY

# 如果开启自动初始化且 action 表为空，则生成合成数据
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

# 若模型产物不存在则训练
if [ ! -f models/news_vectors.pkl ]; then
    echo "==> 模型产物不存在，开始训练"
    python -m src.train
fi

exec "$@"
