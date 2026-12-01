"""PDF 文本层抽取；扫描件转图片后走 OCR。"""

from __future__ import annotations

import tempfile
from pathlib import Path

from . import clean, image


class ParseError(RuntimeError):
    pass


def extract_pdf(path: Path, max_pages: int = 20) -> dict:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise ParseError("服务端缺少 PyMuPDF，无法解析 PDF") from exc

    try:
        doc = fitz.open(path)
    except Exception as exc:  # noqa: BLE001
        raise ParseError(f"PDF 打开失败：{exc}") from exc

    if doc.needs_pass:
        doc.close()
        raise ParseError("不支持加密 PDF，请先解除密码")

    if doc.page_count > max_pages:
        doc.close()
        raise ParseError(f"PDF 页数超过 {max_pages} 页")

    pages = [page.get_text("text") for page in doc]
    text, warnings = clean.clean_pages(pages)
    method = "pdf_text"

    if len(text.replace("\n", "").strip()) < 50:
        # 扫描件：渲染为图片再 OCR
        warnings.append("PDF 文本层为空，已尝试 OCR 识别")
        if not image.available():
            doc.close()
            return {
                "text": text,
                "method": "pdf_scanned_no_ocr",
                "warnings": warnings,
                "pages": doc.page_count,
            }
        ocr_texts: list[str] = []
        with tempfile.TemporaryDirectory() as tmp:
            for index, page in enumerate(doc):
                pix = page.get_pixmap(dpi=200)
                img_path = Path(tmp) / f"page-{index}.png"
                pix.save(img_path)
                result = image.ocr_image(img_path)
                ocr_texts.append(result["text"])
                warnings.extend(result["warnings"])
        text, extra = clean.clean_pages(ocr_texts)
        warnings.extend(extra)
        method = "pdf_ocr"

    pages_count = doc.page_count
    doc.close()
    return {"text": text, "method": method, "warnings": warnings, "pages": pages_count}
