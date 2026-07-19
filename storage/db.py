"""
存储层 - SQLite数据库初始化与连接管理

企业级对应：这里用url字段做UNIQUE约束实现去重，企业级场景下对应HBase的
RowKey设计原则——RowKey本身承担全局唯一+可去重的角色。区别在于：SQLite的
UNIQUE约束是数据库原生能力，而HBase没有原生UNIQUE约束，去重通常要么靠
RowKey设计规避（RowKey=url的hash），要么写入前先做一次读判断，这是HBase场景下
"写入吞吐"与"去重成本"之间需要权衡的设计问题。
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "news.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT,
    publish_time TEXT,
    source TEXT,
    url TEXT NOT NULL UNIQUE,
    collected_at TEXT NOT NULL,
    content_type TEXT DEFAULT 'unknown'
);

CREATE TABLE IF NOT EXISTS news_analysis (
    news_id INTEGER PRIMARY KEY REFERENCES raw_news(id),
    content_type TEXT NOT NULL,
    cleaned_content TEXT,
    companies TEXT,
    sentiment_rule_label TEXT,
    sentiment_rule_score REAL,
    sentiment_llm_label TEXT,
    sentiment_llm_reason TEXT,
    processed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_news_symbol ON raw_news(symbol);
CREATE INDEX IF NOT EXISTS idx_raw_news_publish_time ON raw_news(publish_time);
"""


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        print(f"✓ 数据库已初始化: {DB_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
