"""图片 OCR：优先 RapidOCR；未安装时给出明确降级提示。"""

from __future__ import annotations

import threading
from pathlib import Path

_engine = None
_lock = threading.Lock()
_import_error: str | None = None


def available() -> bool:
    _load_engine()
    return _engine is not None


def _load_engine():
    global _engine, _import_error
    if _engine is not None or _import_error is not None:
        return
    with _lock:
        if _engine is not None or _import_error is not None:
            return
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            _engine = RapidOCR()
        except Exception as exc:  # noqa: BLE001
            try:
                from rapidocr import RapidOCR  # type: ignore

                _engine = RapidOCR()
            except Exception:
                _import_error = str(exc)[:200]


def ocr_image(path: str | Path) -> dict:
    _load_engine()
    if _engine is None:
        return {
            "text": "",
            "method": "ocr_unavailable",
            "warnings": ["未安装 OCR 组件（rapidocr_onnxruntime），图片/扫描件无法识别"],
            "confidence": None,
        }
    result, _ = _engine(str(path))
    if not result:
        return {"text": "", "method": "ocr", "warnings": ["图片中未识别到文字"], "confidence": 0.0}
    texts = [item[1] for item in result if len(item) >= 2]
    scores = [float(item[2]) for item in result if len(item) >= 3]
    mean = round(sum(scores) / len(scores), 3) if scores else None
    warnings = []
    if mean is not None and mean < 0.75:
        warnings.append("OCR 平均置信度偏低，请核对解析结果")
    return {"text": "\n".join(texts), "method": "ocr", "warnings": warnings, "confidence": mean}
