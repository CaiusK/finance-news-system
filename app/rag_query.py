"""
Phase 3b - RAG检索问答

流程：解析问题 -> （可选）按公司名元数据精确过滤 -> 语义相似度排序取TopK -> 
拼接检索到的新闻原文 -> 调用LLM基于这些新闻生成回答

已知限制：companies 字段存储时是逗号拼接的字符串（比如一条新闻涉及多家公司时
会是"公司A,公司B"），用元数据做精确匹配($eq)时，只有当过滤词与该字段完全相等
才会命中。当前watchlist规模小，绝大多数新闻只对应一家公司，这个简化没有实际影响；
但如果未来一条新闻要被多个公司独立检索到，需要换成真正支持多值字段的存储方式
（比如给每个关注的公司建一个布尔字段，或者用支持数组类型的数据库）。
"""

import argparse
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from app.embed_index import get_collection

load_dotenv()

GENERATION_MODEL = "gpt-5.6-luna"
TOP_K = 5

ANSWER_PROMPT = """你是一名财经新闻问答助手。请基于下面提供的新闻原文，回答用户的问题。
只根据提供的新闻内容作答，不要编造新闻中没有的信息。如果提供的新闻不足以回答问题，请明确说明。

【检索到的新闻】
{context}

【用户问题】
{question}

请给出简洁的回答，并在回答中提及具体是哪条新闻支撑了你的判断（用标题指代即可）。

回答正文结束后，另起一行，输出一个JSON对象，标明你在回答中实际引用了上面编号中的第几条新闻
（只写真正用到的编号，没用到的不要写），格式如下，不要用markdown代码块包裹：
{{"used_indices": [1, 2]}}"""


def retrieve(question: str, company: str = None, top_k: int = TOP_K) -> dict:
    collection = get_collection()

    where_filter = {"companies": company} if company else None

    results = collection.query(
        query_texts=[question],
        n_results=top_k,
        where=where_filter,
    )
    return results


def build_context(results: dict) -> str:
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    if not documents:
        return "（未检索到相关新闻）"

    parts = []
    for i, (doc, meta) in enumerate(zip(documents, metadatas), start=1):
        parts.append(
            f"【新闻{i}】\n"
            f"标题: {meta.get('title')}\n"
            f"来源: {meta.get('source')} | 时间: {meta.get('publish_time')} | "
            f"情感倾向: {meta.get('sentiment_llm_label')}\n"
            f"内容: {doc}\n"
        )
    return "\n---\n".join(parts)


def generate_answer(question: str, context: str) -> dict:
    """返回 {"text": 回答正文, "used_indices": [实际引用的新闻编号]}"""
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        max_completion_tokens=500,
        messages=[{"role": "user", "content": ANSWER_PROMPT.format(context=context, question=question)}],
    )
    raw = response.choices[0].message.content

    used_indices = []
    text = raw

    # 尝试从最后一行解析出 {"used_indices": [...]} 这个标记
    lines = raw.strip().split("\n")
    last_line = lines[-1].strip()
    try:
        parsed = json.loads(last_line)
        if "used_indices" in parsed:
            used_indices = parsed["used_indices"]
            text = "\n".join(lines[:-1]).strip()
    except (json.JSONDecodeError, IndexError):
        # 解析失败就保留原始文本、used_indices留空，后续逻辑会降级为显示全部来源
        pass

    return {"text": text, "used_indices": used_indices}


def get_answer(question: str, company: str = None) -> dict:
    """核心RAG逻辑：检索+生成，返回结构化结果，供CLI和Agent复用"""
    import time
    t0 = time.perf_counter()
    results = retrieve(question, company=company)
    t1 = time.perf_counter()
    context = build_context(results)
    gen_result = generate_answer(question, context)
    t2 = time.perf_counter()

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    all_sources = [
        {"title": meta.get("title"), "source": meta.get("source"), "url": meta.get("url")}
        for meta in metadatas
    ]

    used_indices = gen_result["used_indices"]
    if used_indices:
        # 只保留LLM实际引用的来源（编号从1开始，对应列表下标要减1）
        sources = [all_sources[i - 1] for i in used_indices if 1 <= i <= len(all_sources)]
    else:
        # 解析失败或LLM没有标注引用，降级为显示全部检索结果，不隐藏信息
        sources = all_sources

    return {
        "answer": gen_result["text"],
        "sources": sources,
        "context": context,
        "retrieved_count": len(documents),
        "timing": {
            "retrieve_ms": round((t1 - t0) * 1000, 1),
            "generate_ms": round((t2 - t1) * 1000, 1),
        },
    }


def ask(question: str, company: str = None) -> None:
    print(f"问题: {question}")
    if company:
        print(f"公司过滤: {company}")
    print("\n检索中...")

    result = get_answer(question, company=company)

    print(f"\n检索到 {result['retrieved_count']} 条相关新闻:")
    print(result["context"])

    print(f"\n{'=' * 60}")
    print("回答:")
    print(f"{'=' * 60}")
    print(result["answer"])


def main():
    parser = argparse.ArgumentParser(description="财经新闻RAG问答")
    parser.add_argument("question", type=str, help="要提问的问题")
    parser.add_argument("--company", type=str, default=None, help="按公司名精确过滤（可选）")
    args = parser.parse_args()

    ask(args.question, company=args.company)


if __name__ == "__main__":
    main()
