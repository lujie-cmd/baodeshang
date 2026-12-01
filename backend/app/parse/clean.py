"""文本清洗：去页眉页脚、统一空白、检测乱码。"""

from __future__ import annotations

import re
from collections import Counter

_WS = re.compile(r"[ \t　]+")
_BLANK = re.compile(r"\n{3,}")


def clean_pages(pages: list[str]) -> tuple[str, list[str]]:
    warnings: list[str] = []

    # 去掉在多页重复出现的页眉/页脚行
    if len(pages) > 2:
        line_counter: Counter[str] = Counter()
        for page in pages:
            for line in {ln.strip() for ln in page.splitlines() if ln.strip()}:
                line_counter[line] += 1
        repeated = {
            line for line, n in line_counter.items()
            if n >= max(3, len(pages) // 2) and len(line) <= 40
        }
        pages = [
            "\n".join(ln for ln in page.splitlines() if ln.strip() not in repeated)
            for page in pages
        ]

    text = "\n".join(pages)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("﻿", "")
    text = _WS.sub(" ", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    text = _BLANK.sub("\n\n", text).strip()

    if not text:
        warnings.append("未提取到任何文本")
    garbled = text.count("�") / max(1, len(text))
    if garbled > 0.03:
        warnings.append("文档含较多乱码，解析结果可能不准确")

    return text, warnings
