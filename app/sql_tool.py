"""
Agent的SQL工具 —— 处理能被翻译成精确统计/过滤条件的问题

安全设计说明：LLM只负责从用户问题中抽取参数（公司名、情感类型），
不负责生成SQL语句本身。真正执行的SQL是下面写死的参数化查询模板，
用 ? 占位符传参，避免LLM生成的内容被拼接进SQL造成注入风险。
"""

from storage.db import get_connection


def count_news(company: str = None, sentiment: str = None) -> int:
    """按公司名/情感倾向统计新闻条数"""
    conn = get_connection()

    query = """
        SELECT COUNT(*) FROM news_analysis a
        JOIN raw_news r ON a.news_id = r.id
        WHERE a.content_type = 'normal_text'
    """
    params = []

    if company:
        query += " AND a.companies LIKE ?"
        params.append(f"%{company}%")
    if sentiment:
        query += " AND a.sentiment_llm_label = ?"
        params.append(sentiment)

    cursor = conn.execute(query, params)
    count = cursor.fetchone()[0]
    conn.close()
    return count


def list_news(company: str = None, sentiment: str = None, limit: int = 10) -> list:
    """按公司名/情感倾向列出新闻标题、时间、情感"""
    conn = get_connection()

    query = """
        SELECT r.title, r.publish_time, a.sentiment_llm_label
        FROM news_analysis a
        JOIN raw_news r ON a.news_id = r.id
        WHERE a.content_type = 'normal_text'
    """
    params = []

    if company:
        query += " AND a.companies LIKE ?"
        params.append(f"%{company}%")
    if sentiment:
        query += " AND a.sentiment_llm_label = ?"
        params.append(sentiment)

    query += " ORDER BY r.publish_time DESC LIMIT ?"
    params.append(limit)

    cursor = conn.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def sql_answer(company: str = None, sentiment: str = None) -> dict:
    """组装SQL工具的最终回答：统计数字 + 具体新闻列表"""
    import time
    t0 = time.perf_counter()
    count = count_news(company=company, sentiment=sentiment)
    rows = list_news(company=company, sentiment=sentiment, limit=5)
    t1 = time.perf_counter()

    condition_desc = "、".join(filter(None, [company, sentiment and f"{sentiment}情感"])) or "全部"

    lines = [f"符合条件（{condition_desc}）的新闻共 {count} 条。"]
    if rows:
        lines.append("\n最近的几条：")
        for title, publish_time, label in rows:
            lines.append(f"- [{label}] {title}（{publish_time}）")

    return {
        "answer": "\n".join(lines),
        "count": count,
        "rows": rows,
        "timing": {"query_ms": round((t1 - t0) * 1000, 1)},
    }
