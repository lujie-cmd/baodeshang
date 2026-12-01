"""Word / RTF / 文本 / HTML 解析。"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from . import clean


class ParseError(RuntimeError):
    pass


def extract_docx(path: Path) -> dict:
    try:
        from docx import Document
    except ImportError as exc:
        raise ParseError("服务端缺少 python-docx") from exc

    try:
        doc = Document(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ParseError(f"DOCX 打开失败：{exc}") from exc

    parts: list[str] = []
    for section in doc.sections:
        for header in (section.header, section.footer):
            for para in header.paragraphs:
                if para.text.strip():
                    parts.append(para.text)
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    text, warnings = clean.clean_pages(["\n".join(parts)])
    return {"text": text, "method": "docx", "warnings": warnings}


def extract_doc(path: Path) -> dict:
    """旧版 .doc 用 LibreOffice 转 docx；没有装则明确报错。"""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise ParseError("服务端未安装 LibreOffice，暂不支持 .doc，请另存为 .docx 或 PDF")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "docx", "--outdir", tmp, str(path)],
            check=True, capture_output=True, timeout=90,
        )
        converted = Path(tmp) / (path.stem + ".docx")
        if not converted.exists():
            raise ParseError(".doc 转换失败")
        return extract_docx(converted)


def extract_text_file(path: Path) -> dict:
    try:
        from charset_normalizer import from_bytes
    except ImportError:
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
    else:
        best = from_bytes(path.read_bytes()).best()
        text = str(best) if best else path.read_text(encoding="utf-8", errors="replace")
    cleaned, warnings = clean.clean_pages([text])
    return {"text": cleaned, "method": "text", "warnings": warnings}


def extract_html(path: Path) -> dict:
    try:
        from bs4 import BeautifulSoup
    except ImportError as exc:
        raise ParseError("服务端缺少 beautifulsoup4") from exc
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    cleaned, warnings = clean.clean_pages([soup.get_text("\n")])
    return {"text": cleaned, "method": "html", "warnings": warnings}


def extract_rtf(path: Path) -> dict:
    try:
        from striprtf.striprtf import rtf_to_text
    except ImportError as exc:
        raise ParseError("服务端缺少 striprtf") from exc
    raw = path.read_text(encoding="utf-8", errors="replace")
    cleaned, warnings = clean.clean_pages([rtf_to_text(raw)])
    return {"text": cleaned, "method": "rtf", "warnings": warnings}
