"""数据库连接与数据访问层。支持 PostgreSQL 双库架构：
- 产品库（product）：存储新闻产品信息
- 行为库（action）：存储用户行为记录和推荐结果
"""
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

from src.config import DATA_DIR

# psycopg2 仅在连接 PostgreSQL 时加载
_psycopg2 = None
_execute_values = None


def _load_psycopg2():
    global _psycopg2, _execute_values
    if _psycopg2 is None:
        import psycopg2
        from psycopg2.extras import execute_values
        _psycopg2 = psycopg2
        _execute_values = execute_values


def parse_db_url(url: str):
    parsed = urlparse(url)
    scheme = parsed.scheme
    if "sqlite" in scheme:
        path = parsed.path or str(DATA_DIR / "news_rec.db")
        # 兼容 sqlite:///./relative/path 写法
        if path.startswith("/./"):
            path = path[1:]
        elif path.startswith("/../"):
            path = path[1:]
        return "sqlite", path
    return "postgres", {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "dbname": parsed.path.lstrip("/") if parsed.path else "",
        "user": parsed.username or "",
        "password": parsed.password or "",
    }


def get_connection(url: str):
    if not url:
        raise ValueError("数据库 URL 为空")
    db_type, info = parse_db_url(url)
    if db_type == "sqlite":
        return sqlite3.connect(info)
    _load_psycopg2()
    return _psycopg2.connect(**info)


def _adapt_sql_for_sqlite(sql: str) -> str:
    """将 PostgreSQL SQL 适配为 SQLite SQL。"""
    sql = sql.replace("JSONB", "TEXT")
    sql = sql.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    sql = sql.replace("ON CONFLICT (dataId) DO NOTHING", "")
    return sql


def _execute_init_sql(url: str, sql_path: str):
    db_type, _ = parse_db_url(url)
    cur = get_connection(url).cursor()
    with open(sql_path, "r") as f:
        sql = f.read()
    if db_type == "sqlite":
        sql = _adapt_sql_for_sqlite(sql)
        cur.executescript(sql)
    else:
        cur.execute(sql)


def create_tables(product_url: str, action_url: str):
    """初始化 product 库和 action 库的表结构。"""
    if product_url:
        conn = get_connection(product_url)
        try:
            _execute_init_sql(product_url, "scripts/init_product_db.sql")
            conn.commit()
        finally:
            conn.close()

    if action_url:
        conn = get_connection(action_url)
        try:
            _execute_init_sql(action_url, "scripts/init_action_db.sql")
            conn.commit()
        finally:
            conn.close()


def load_products(product_url: str):
    """读取新闻产品表，返回 DataFrame。
    字段：dataId, dataName, meta, productTime, localPath
    """
    import pandas as pd

    conn = get_connection(product_url)
    try:
        df = pd.read_sql("SELECT dataId, dataName, meta, productTime, localPath FROM product", conn)
    finally:
        conn.close()

    if not df.empty:
        df["productTime"] = pd.to_datetime(df["productTime"], errors="coerce")
        # meta 字段在 PG 中是 JSONB，pandas 读取后可能是 dict 或字符串
        df["meta"] = df["meta"].apply(_normalize_meta)
    return df


def _normalize_meta(value):
    """将 meta 字段统一转为 Python dict。"""
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}
    return {}


def load_actions(action_url: str, user_name: str = None, recent_days: int = None):
    """读取用户行为表，返回 DataFrame。
    字段：id, user_name, outer_text, action_type, start_time, end_time, duration
    """
    import pandas as pd
    from datetime import datetime, timedelta

    db_type, _ = parse_db_url(action_url)
    conn = get_connection(action_url)
    try:
        sql = "SELECT id, user_name, outer_text, action_type, start_time, end_time, duration FROM action"
        params = []
        conditions = []
        placeholder = "?" if db_type == "sqlite" else "%s"

        if user_name:
            conditions.append(f"user_name = {placeholder}")
            params.append(user_name)
        if recent_days is not None:
            cutoff = datetime.now() - timedelta(days=recent_days)
            conditions.append(f"start_time >= {placeholder}")
            params.append(cutoff)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY start_time"

        df = pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()

    if not df.empty:
        df["start_time"] = pd.to_datetime(df["start_time"])
        df["end_time"] = pd.to_datetime(df["end_time"])
    return df


def insert_actions(action_rows, action_url: str, batch_size: int = 200):
    """批量写入行为记录。action_rows: list of dicts。"""
    if not action_rows:
        return

    db_type, _ = parse_db_url(action_url)
    conn = get_connection(action_url)
    try:
        cur = conn.cursor()
        rows = [
            (r["user_name"], r["outer_text"], r["action_type"],
             r["start_time"], r["end_time"], r["duration"])
            for r in action_rows
        ]
        if db_type == "postgres":
            _load_psycopg2()
            for i in range(0, len(rows), batch_size):
                _execute_values(
                    cur,
                    """INSERT INTO action
                       (user_name, outer_text, action_type, start_time, end_time, duration)
                       VALUES %s""",
                    rows[i:i + batch_size],
                )
        else:
            cur.executemany(
                """INSERT INTO action
                   (user_name, outer_text, action_type, start_time, end_time, duration)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                rows,
            )
        conn.commit()
    finally:
        conn.close()


def insert_recommendations(rec_rows, action_url: str, batch_size: int = 100):
    """批量写入推荐结果到 recommend 表。rec_rows: list of dicts。
    每个 dict 需要包含：user_name, dataId, dataName, meta, productTime, localPath, recommendReason, score
    """
    if not rec_rows:
        return

    db_type, _ = parse_db_url(action_url)
    conn = get_connection(action_url)
    try:
        cur = conn.cursor()
        rows = []
        for r in rec_rows:
            meta = r.get("meta", {})
            if isinstance(meta, dict):
                meta = json.dumps(meta, ensure_ascii=False)
            rows.append((
                r["user_name"],
                r["dataId"],
                r["dataName"],
                meta,
                r.get("productTime"),
                r.get("localPath"),
                r.get("recommendReason", ""),
                r.get("score"),
            ))

        if db_type == "postgres":
            _load_psycopg2()
            for i in range(0, len(rows), batch_size):
                _execute_values(
                    cur,
                    """INSERT INTO recommend
                       (user_name, dataId, dataName, meta, productTime, localPath, recommendReason, score)
                       VALUES %s""",
                    rows[i:i + batch_size],
                )
        else:
            cur.executemany(
                """INSERT INTO recommend
                   (user_name, dataId, dataName, meta, productTime, localPath, recommendReason, score)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
        conn.commit()
    finally:
        conn.close()


def clear_recommendations(action_url: str, user_name: str = None):
    """清空推荐结果，可选指定用户。"""
    db_type, _ = parse_db_url(action_url)
    conn = get_connection(action_url)
    try:
        cur = conn.cursor()
        if user_name:
            cur.execute("DELETE FROM recommend WHERE user_name = %s", (user_name,))
        else:
            cur.execute("DELETE FROM recommend")
        conn.commit()
    finally:
        conn.close()
