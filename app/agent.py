"""
Phase 4a - Agent路由核心

单次LLM调用完成两件事：判断问题该走SQL还是RAG、抽取问题中的关键参数。
路由后分别调用 sql_tool 或 rag_query 的对应逻辑。
"""

import argparse
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from app.sql_tool import sql_answer
from app.rag_query import get_answer as rag_get_answer

load_dotenv()

ROUTE_MODEL = "gpt-5.6-luna"

KNOWN_COMPANIES = ["宁德时代", "贵州茅台", "平安银行", "中国平安", "东方财富"]

ROUTING_PROMPT = """你是一个财经新闻问答系统的路由助手。请分析用户的问题，判断应该用哪种方式回答：

- "sql"：问题能被翻译成明确的统计/过滤条件，比如"有几条""多少条""列出所有...的新闻"，答案是精确可枚举的
- "rag"：问题需要理解语义、总结内容，比如"有什么好消息""最近怎么样""发生了什么"，没办法用固定字段直接筛选出精确答案

同时请从问题中抽取以下参数（找不到就填null）：
- company: 提到的公司名，只能是这几个之一：{companies}，其他情况一律填null
- sentiment: 提到的情感倾向，只能是"正面"/"负面"/"中性"之一，没提到就填null

用户问题：{question}

只返回一个JSON对象，不要有任何多余文字、不要用markdown代码块包裹：
{{"route": "sql或rag", "company": "...", "sentiment": "...", "reasoning": "一句话说明判断依据"}}"""


def classify(question: str) -> dict:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=ROUTE_MODEL,
        max_completion_tokens=200,
        messages=[{
            "role": "user",
            "content": ROUTING_PROMPT.format(
                companies="、".join(KNOWN_COMPANIES), question=question
            ),
        }],
    )
    raw = response.choices[0].message.content.strip()
    return json.loads(raw)


def run(question: str) -> dict:
    import time
    t_start = time.perf_counter()

    classification = classify(question)
    t_classify = time.perf_counter()

    route = classification.get("route")
    company = classification.get("company")
    sentiment = classification.get("sentiment")

    if route == "sql":
        result = sql_answer(company=company, sentiment=sentiment)
    else:
        result = rag_get_answer(question, company=company)

    t_end = time.perf_counter()

    timing = {"classify_ms": round((t_classify - t_start) * 1000, 1)}
    timing.update(result.get("timing", {}))
    timing["total_ms"] = round((t_end - t_start) * 1000, 1)

    print(f"[计时] {question} -> {timing}")

    return {
        "question": question,
        "route": route,
        "reasoning": classification.get("reasoning"),
        "company": company,
        "sentiment": sentiment,
        "answer": result["answer"],
        "sources": result.get("sources", []),
        "timing": timing,
    }


def main():
    parser = argparse.ArgumentParser(description="财经新闻分析Agent")
    parser.add_argument("question", type=str, help="要提问的问题")
    args = parser.parse_args()

    result = run(args.question)

    print(f"问题: {result['question']}")
    print(f"路由: {result['route']}（{result['reasoning']}）")
    print(f"抽取参数: company={result['company']}, sentiment={result['sentiment']}")
    print(f"\n{'=' * 60}")
    print("回答:")
    print(f"{'=' * 60}")
    print(result["answer"])


if __name__ == "__main__":
    main()
