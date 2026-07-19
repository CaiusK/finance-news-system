"""
处理层 - 公司实体识别（词典匹配法）
"""

from processing.company_dict import COMPANY_NAMES


def extract_companies(text: str) -> list:
    """在文本中查找已知公司名，返回命中的公司名列表（去重，保持出现顺序）"""
    if not text:
        return []

    found = []
    for name in COMPANY_NAMES:
        if name in text and name not in found:
            found.append(name)
    return found
