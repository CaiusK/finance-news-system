"""
处理层 - LLM情感分析（与规则词典法做对照）

需要项目根目录的 .env 文件里配置：OPENAI_API_KEY=你的实际key

模型选择说明：用 gpt-5.6-luna，这是OpenAI针对分类/抽取类轻量任务推出的
性价比档位（2026年7月发布）。如果这个模型字符串报错，说明命名可能已经
变化，请把完整报错贴回来，不要自行猜测替换成别的模型。
"""

import json
import os

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("未找到 OPENAI_API_KEY，请检查 .env 文件是否已创建")
        _client = OpenAI(api_key=api_key)
    return _client


SENTIMENT_PROMPT = """你是一名财经新闻情感分析助手。请判断以下新闻对相关公司的情感倾向。

新闻内容：
{content}

请只返回一个JSON对象，不要有任何其他文字、不要用markdown代码块包裹，格式如下：
{{"label": "正面", "reason": "一句话说明判断依据，不超过30字"}}

label 只能是「正面」「负面」「中性」三选一。"""


def sentiment_llm_score(text: str) -> dict:
    """调用LLM做情感分析，返回 {"label": ..., "reason": ...}；调用失败时返回 label=None"""
    if not text:
        return {"label": None, "reason": "内容为空"}

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model="gpt-5.6-luna",
            max_completion_tokens=150,
            messages=[{"role": "user", "content": SENTIMENT_PROMPT.format(content=text[:800])}],
        )
        raw_text = response.choices[0].message.content.strip()
        parsed = json.loads(raw_text)
        return {"label": parsed.get("label"), "reason": parsed.get("reason", "")}
    except json.JSONDecodeError as e:
        return {"label": None, "reason": f"JSON解析失败: {e}"}
    except Exception as e:
        return {"label": None, "reason": f"{type(e).__name__}: {e}"}
