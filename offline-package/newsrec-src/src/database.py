"""数据库连接与表初始化。支持 PostgreSQL 与 SQLite。"""
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

from src.config import DEFAULT_DATABASE_URL, DATA_DIR

# psycopg2 仅在连接 PostgreSQL 时加载，避免本地 SQLite 测试缺少依赖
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
        return "sqlite", path
    # postgres://user:pass@host:port/dbname
    return "postgres", {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "dbname": parsed.path.lstrip("/") if parsed.path else "",
        "user": parsed.username or "",
        "password": parsed.password or "",
    }


def get_connection(url: str = DEFAULT_DATABASE_URL):
    db_type, info = parse_db_url(url)
    if db_type == "sqlite":
        conn = sqlite3.connect(info, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        return conn
    _load_psycopg2()
    return _psycopg2.connect(**info)


_CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS news (
    id SERIAL PRIMARY KEY,
    title TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS behaviors (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    action_type TEXT NOT NULL,
    element TEXT NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    duration INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_behaviors_user ON behaviors(username);
CREATE INDEX IF NOT EXISTS idx_behaviors_time ON behaviors(start_time);
"""


def create_tables(url: str = DEFAULT_DATABASE_URL):
    db_type, _ = parse_db_url(url)
    conn = get_connection(url)
    try:
        cur = conn.cursor()
        sql = _CREATE_TABLES_SQL
        # SQLite 不支持 SERIAL，做简单适配
        if db_type == "sqlite":
            sql = sql.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            cur.executescript(sql)
        else:
            cur.execute(sql)
        conn.commit()
    finally:
        conn.close()


def insert_news(news_rows, url: str = DEFAULT_DATABASE_URL):
    """news_rows: list of dicts with title, category, summary."""
    db_type, _ = parse_db_url(url)
    conn = get_connection(url)
    try:
        cur = conn.cursor()
        if db_type == "postgres":
            _load_psycopg2()
            _execute_values(
                cur,
                "INSERT INTO news (title, category, summary) VALUES %s ON CONFLICT (title) DO NOTHING",
                [(r["title"], r["category"], r.get("summary", "")) for r in news_rows],
            )
        else:
            cur.executemany(
                "INSERT OR IGNORE INTO news (title, category, summary) VALUES (?, ?, ?)",
                [(r["title"], r["category"], r.get("summary", "")) for r in news_rows],
            )
        conn.commit()
    finally:
        conn.close()


def insert_behaviors(behavior_rows, url: str = DEFAULT_DATABASE_URL, batch_size: int = 200):
    db_type, _ = parse_db_url(url)
    conn = get_connection(url)
    try:
        cur = conn.cursor()
        rows = [
            (r["username"], r["action_type"], r["element"],
             r["start_time"], r["end_time"], r["duration"])
            for r in behavior_rows
        ]
        if db_type == "postgres":
            _load_psycopg2()
            for i in range(0, len(rows), batch_size):
                _execute_values(
                    cur,
                    """INSERT INTO behaviors
                       (username, action_type, element, start_time, end_time, duration)
                       VALUES %s""",
                    rows[i:i + batch_size],
                )
        else:
            cur.executemany(
                """INSERT INTO behaviors
                   (username, action_type, element, start_time, end_time, duration)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                rows,
            )
        conn.commit()
    finally:
        conn.close()
