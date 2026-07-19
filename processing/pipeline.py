"""
Phase 2 - 处理层主流程
"""

import time
from datetime import datetime

from storage.db import get_connection, init_db
from processing.clean import clean_content, detect_content_type
from processing.entity_extract import extract_companies
from processing.sentiment_rule import sentiment_rule_score
from processing.sentiment_llm import sentiment_llm_score

LLM_REQUEST_INTERVAL_SECONDS = 1


def fetch_unprocessed(conn) -> list:
    cursor = conn.execute(
        """
        SELECT r.id, r.content
        FROM raw_news r
        LEFT JOIN news_analysis a ON r.id = a.news_id
        WHERE a.news_id IS NULL
        """
    )
    return cursor.fetchall()


def process_one(conn, news_id: int, raw_content: str) -> str:
    content_type = detect_content_type(raw_content)

    if content_type != "normal_text":
        conn.execute(
            """
            INSERT INTO news_analysis
                (news_id, content_type, cleaned_content, companies,
                 sentiment_rule_label, sentiment_rule_score,
                 sentiment_llm_label, sentiment_llm_reason, processed_at)
            VALUES (?, ?, NULL, NULL, NULL, NULL, NULL, NULL, ?)
            """,
            (news_id, content_type, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()
        return f"跳过（{content_type}）"

    cleaned = clean_content(raw_content)
    companies = extract_companies(cleaned)
    rule_result = sentiment_rule_score(cleaned)
    llm_result = sentiment_llm_score(cleaned)
    time.sleep(LLM_REQUEST_INTERVAL_SECONDS)

    conn.execute(
        """
        INSERT INTO news_analysis
            (news_id, content_type, cleaned_content, companies,
             sentiment_rule_label, sentiment_rule_score,
             sentiment_llm_label, sentiment_llm_reason, processed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            news_id,
            content_type,
            cleaned,
            ",".join(companies) if companies else None,
            rule_result["label"],
            rule_result["score"],
            llm_result["label"],
            llm_result["reason"],
            datetime.now().isoformat(timespec="seconds"),
        ),
    )
    conn.commit()

    return (
        f"规则法={rule_result['label']}({rule_result['score']}) | "
        f"LLM法={llm_result['label']}（{llm_result['reason']}） | "
        f"公司={companies or '无'}"
    )


def main():
    init_db()
    conn = get_connection()

    rows = fetch_unprocessed(conn)
    print(f"待处理新闻: {len(rows)}条\n")

    for i, (news_id, content) in enumerate(rows):
        print(f"[{i + 1}/{len(rows)}] news_id={news_id}")
        try:
            result = process_one(conn, news_id, content)
            print(f"  {result}")
        except Exception as e:
            print(f"  ✗ 处理失败: {type(e).__name__}: {e}")

    conn.close()
    print("\n处理完成。")


if __name__ == "__main__":
    main()
