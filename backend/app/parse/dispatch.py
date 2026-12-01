"""按扩展名/magic 分派到具体解析器。"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from . import image, office, pdf
from .office import ParseError

PDF_MAGIC = b"%PDF"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def sniff(path: Path) -> str:
    """优先看文件头，扩展名只作参考。"""
    head = path.read_bytes()[:8]
    if head.startswith(PDF_MAGIC):
        return "pdf"
    if head.startswith(b"\x89PNG") or head.startswith(b"\xff\xd8") or head.startswith(b"RIFF"):
        return "image"
    if head.startswith(b"PK"):
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
            if any(n.startswith("word/") for n in names):
                return "docx"
        except zipfile.BadZipFile:
            pass
    ext = path.suffix.lower()
    if ext == ".doc":
        return "doc"
    if ext in {".txt", ".md", ".markdown"}:
        return "text"
    if ext in {".html", ".htm"}:
        return "html"
    if ext == ".rtf":
        return "rtf"
    if ext in IMAGE_EXT:
        return "image"
    raw = path.read_bytes()[:2048]
    if raw.lstrip().startswith((b"<html", b"<!doctype", b"<HTML")):
        return "html"
    if re.search(rb"\\rtf", raw[:20]):
        return "rtf"
    return "unknown"


def extract(path: Path) -> dict:
    kind = sniff(path)
    if kind == "pdf":
        return pdf.extract_pdf(path)
    if kind == "docx":
        return office.extract_docx(path)
    if kind == "doc":
        return office.extract_doc(path)
    if kind == "text":
        return office.extract_text_file(path)
    if kind == "html":
        return office.extract_html(path)
    if kind == "rtf":
        return office.extract_rtf(path)
    if kind == "image":
        result = image.ocr_image(path)
        return {
            "text": result["text"],
            "method": result["method"],
            "warnings": result["warnings"],
        }
    raise ParseError(f"不支持的文件类型：{path.suffix or '未知'}")
