"""
处理层 - 文本清洗与内容类型判定

判定逻辑说明：Phase 1验证时发现，stock_news_em 的 content 字段偶尔会混入
行情数据表格（大量数字+股票代码堆砌，没有正常语句结构），这类内容不适合
做NER/情感分析，需要先识别出来并跳过。
"""

import re

_PUNCT_PATTERN = re.compile(r"[，。！？；]")
_DIGIT_PATTERN = re.compile(r"[\d.]")


def strip_html(text: str) -> str:
    """去除HTML标签和多余空白"""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def detect_content_type(text: str) -> str:
    """
    判断内容类型：normal_text（正常新闻正文）/ market_data_table（行情数据表格）/ empty（空）
    """
    if not text or len(text.strip()) == 0:
        return "empty"

    total_len = len(text)
    digit_count = len(_DIGIT_PATTERN.findall(text))
    punct_count = len(_PUNCT_PATTERN.findall(text))

    digit_ratio = digit_count / total_len if total_len > 0 else 0

    if digit_ratio > 0.25 and punct_count < 3:
        return "market_data_table"

    return "normal_text"


def clean_content(raw_text: str) -> str:
    """完整清洗流程：去HTML -> 去多余空白"""
    return strip_html(raw_text)
