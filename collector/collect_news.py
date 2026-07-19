"""
Phase 1 - 新闻采集入库脚本（正式采集，非验证）

跟 verify_data_sources.py 的区别：
- verify脚本只抓样本、不入库，目的是"看数据长什么样"
- 本脚本是正式采集流程：批量抓取 -> 去重入库 -> 记录采集统计

数据源：仅使用 stock_news_em（东方财富个股新闻）
main_cx（财新网）已在Phase 0验证阶段排除，详见 verify_data_sources.py 中的说明。
"""

import sqlite3
import time
from datetime import datetime

import akshare as ak

from storage.db import get_connection, init_db

# 监控的股票代码清单：demo阶段先覆盖几家有代表性的公司
# 后续如果要规模化，这里应该改成从配置文件读取，而不是硬编码
WATCHLIST = [
    "300750",  # 宁德时代
    "600519",  # 贵州茅台
    "000001",  # 平安银行
    "601318",  # 中国平安
    "300059",  # 东方财富
]

REQUEST_INTERVAL_SECONDS = 2  # 请求间隔：对公开接口保持基本的访问礼貌


def collect_for_symbol(conn: sqlite3.Connection, symbol: str) -> dict:
    """采集单个股票代码的新闻，插入数据库，返回本次采集的统计信息"""
    stats = {"symbol": symbol, "fetched": 0, "inserted": 0, "duplicated": 0, "error": None}

    try:
        df = ak.stock_news_em(symbol=symbol)
    except Exception as e:
        stats["error"] = f"{type(e).__name__}: {e}"
        print(f"  ✗ {symbol} 采集失败: {stats['error']}")
        return stats

    if df is None or df.empty:
        print(f"  ⚠ {symbol} 返回空数据")
        return stats

    stats["fetched"] = len(df)
    collected_at = datetime.now().isoformat(timespec="seconds")

    for _, row in df.iterrows():
        try:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO raw_news
                    (symbol, title, content, publish_time, source, url, collected_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    row.get("新闻标题"),
                    row.get("新闻内容"),
                    row.get("发布时间"),
                    row.get("文章来源"),
                    row.get("新闻链接"),
                    collected_at,
                ),
            )
            if cursor.rowcount > 0:
                stats["inserted"] += 1
            else:
                stats["duplicated"] += 1
        except sqlite3.Error as e:
            print(f"  ✗ 单条插入失败（symbol={symbol}）: {e}")

    conn.commit()
    print(
        f"  ✓ {symbol}: 抓取{stats['fetched']}条, "
        f"新增{stats['inserted']}条, 重复跳过{stats['duplicated']}条"
    )
    return stats


def main():
    print("初始化数据库...")
    init_db()

    conn = get_connection()
    all_stats = []

    print(f"\n开始采集 {len(WATCHLIST)} 只股票的新闻...")
    for i, symbol in enumerate(WATCHLIST):
        print(f"\n[{i + 1}/{len(WATCHLIST)}] {symbol}")
        stats = collect_for_symbol(conn, symbol)
        all_stats.append(stats)

        if i < len(WATCHLIST) - 1:
            time.sleep(REQUEST_INTERVAL_SECONDS)

    conn.close()

    print(f"\n{'=' * 60}")
    print("采集汇总")
    print(f"{'=' * 60}")
    total_fetched = sum(s["fetched"] for s in all_stats)
    total_inserted = sum(s["inserted"] for s in all_stats)
    total_duplicated = sum(s["duplicated"] for s in all_stats)
    errors = [s for s in all_stats if s["error"]]

    print(f"总抓取: {total_fetched}条")
    print(f"新增入库: {total_inserted}条")
    print(f"重复跳过: {total_duplicated}条")
    if errors:
        print(f"失败: {len(errors)}只股票 -> {[s['symbol'] for s in errors]}")
    print(f"\n数据库位置: data/news.db")
    print('下一步：可用 sqlite3 data/news.db "SELECT symbol, COUNT(*) FROM raw_news GROUP BY symbol;" 查看入库情况')


if __name__ == "__main__":
    main()
