"""
Phase 0 - 数据源验证脚本

目的：不做正式采集，只验证候选接口"能不能用、数据长什么样、字段够不够"，
      为后续存储层的表结构设计提供依据。

用法：
    python collector/verify_data_sources.py

产出：
    data/raw/verify_<接口名>.json   每个接口抓到的原始样本（前N条）
    终端打印每个接口的字段结构、样本条数、是否成功

本脚本刻意不做定时调度、不做去重入库——那些是Phase 1的事。
"""

# 数据源选型决策记录：
# stock_news_main_cx（财新网）已在Phase 0验证阶段排除。原因：
# 1) summary字段仅为一句话导语，信息量不足以支撑NLP处理
# 2) 财新网正文内容在付费墙之后，二次抓取全文涉及绕过付费墙的版权风险
# 评估后主动放弃该数据源，仅保留 stock_news_em 作为正式数据源。

import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd

# 项目根目录 / 输出目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 候选接口清单：(接口名, 调用函数, 调用参数, 一句话说明)
# 后续如果要加新接口，在这里追加一行即可，不需要改下面的逻辑
CANDIDATES = [
    (
        "stock_news_em",
        lambda: ak.stock_news_em(symbol="300750"),  # 以宁德时代为例，验证个股新闻粒度
        "东方财富-个股新闻，验证「某公司最近有什么新闻」这类查询的数据基础",
    ),
]

SAMPLE_SIZE = 15  # 每个接口只保存前N条做样本检查，避免文件过大


def verify_one(name: str, call_fn, description: str) -> dict:
    """调用单个接口，返回验证结果摘要（成功/失败、字段、样本路径等）"""
    print(f"\n{'=' * 60}")
    print(f"接口: {name}")
    print(f"说明: {description}")
    print(f"{'=' * 60}")

    result = {
        "interface": name,
        "description": description,
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "success": False,
        "row_count": None,
        "columns": None,
        "sample_file": None,
        "error": None,
    }

    try:
        df = call_fn()

        if not isinstance(df, pd.DataFrame) or df.empty:
            result["error"] = "接口返回为空（可能是当天无数据，也可能接口已失效，需要人工确认）"
            print(f"⚠ {result['error']}")
            return result

        result["success"] = True
        result["row_count"] = len(df)
        result["columns"] = df.columns.tolist()

        print(f"✓ 调用成功，共 {len(df)} 条")
        print(f"✓ 字段: {result['columns']}")
        print("\n样本前3条:")
        print(df.head(3).to_string())

        # 保存样本到 data/raw，供后续设计存储表结构时参考真实数据形态
        sample_path = RAW_DIR / f"verify_{name}.json"
        sample_records = df.head(SAMPLE_SIZE).to_dict(orient="records")
        sample_path.write_text(
            json.dumps(sample_records, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        result["sample_file"] = str(sample_path.relative_to(PROJECT_ROOT))
        print(f"\n✓ 样本已保存: {result['sample_file']}")

    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        print(f"✗ 调用失败: {result['error']}")
        print("（完整堆栈仅供排查，正式采集脚本里不需要打印这么详细）")
        traceback.print_exc(limit=3, file=sys.stdout)

    return result


def main():
    print(f"AKShare 版本: {ak.__version__}")
    print(f"开始验证 {len(CANDIDATES)} 个候选接口...")

    summary = [verify_one(name, fn, desc) for name, fn, desc in CANDIDATES]

    print(f"\n\n{'#' * 60}")
    print("验证汇总")
    print(f"{'#' * 60}")
    for r in summary:
        status = "✓ 可用" if r["success"] else "✗ 不可用"
        detail = f"{r['row_count']}条, 字段{len(r['columns'])}个" if r["success"] else r["error"]
        print(f"  [{status}] {r['interface']}: {detail}")

    # 汇总结果也存一份，方便后续复盘/贴给Claude看
    summary_path = RAW_DIR / "verify_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"\n汇总已保存: {summary_path.relative_to(PROJECT_ROOT)}")
    print("\n下一步：把这份汇总 + 任意一个样本json的内容贴给Claude，一起设计存储层表结构。")


if __name__ == "__main__":
    main()
