"""
处理层 - 规则词典法情感分析（传统NLP方法，作为LLM方法的对照组）
"""

import jieba

POSITIVE_WORDS = [
    "增长", "上涨", "盈利", "突破", "战略合作", "中标", "获得订单",
    "扩产", "向好", "提升", "超预期", "签署", "创新高", "回暖",
]

NEGATIVE_WORDS = [
    "下滑", "亏损", "违约", "处罚", "减持", "诉讼", "暴跌", "退市",
    "裁员", "不及预期", "风险", "下跌", "预警", "调查",
]


def sentiment_rule_score(text: str) -> dict:
    """返回 {"label": "正面/负面/中性", "score": float, "matched_words": [...]}"""
    if not text:
        return {"label": "中性", "score": 0.0, "matched_words": []}

    words = list(jieba.cut(text))
    matched = []
    pos_count = 0
    neg_count = 0

    for w in words:
        if w in POSITIVE_WORDS:
            pos_count += 1
            matched.append(f"+{w}")
        elif w in NEGATIVE_WORDS:
            neg_count += 1
            matched.append(f"-{w}")

    score = pos_count - neg_count

    if score > 0:
        label = "正面"
    elif score < 0:
        label = "负面"
    else:
        label = "中性"

    return {"label": label, "score": float(score), "matched_words": matched}
