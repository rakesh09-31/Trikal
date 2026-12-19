"""Modular text & OCR extraction service supporting native PDFs, scanned PDFs, images, and CSVs."""

import csv
from dataclasses import dataclass
import io
import os
from typing import Any


class OCRConfigurationError(RuntimeError):
    """Raised when Tesseract OCR is required but unavailable or misconfigured."""


@dataclass
class ExtractedPageText:
    page_number: int
    text: str
    method: str  # 'pdf_native' | 'pdf_ocr' | 'image_ocr' | 'csv_direct'


@dataclass
class TextExtractionResult:
    full_text: str
    pages: list[ExtractedPageText]
    method: str
    page_count: int
    warnings: list[str]


def _configure_tesseract(tesseract_cmd: str) -> Any:
    try:
        import pytesseract  # type: ignore[import-untyped]
    except ImportError as exc:
        raise OCRConfigurationError(
            "pytesseract is not installed in the backend environment."
        ) from exc

    if tesseract_cmd and os.path.exists(tesseract_cmd):
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    else:
        raise OCRConfigurationError(
            f"Tesseract OCR executable not found at '{tesseract_cmd}'. "
            "Install Tesseract OCR and set TESSERACT_CMD in backend/.env."
        )
    return pytesseract


def _extract_csv(content: bytes) -> TextExtractionResult:
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1", errors="replace")

    reader = csv.reader(io.StringIO(decoded))
    lines: list[str] = []
    for idx, row in enumerate(reader):
        if idx >= 500:
            break
        lines.append(" | ".join(cell.strip() for cell in row))
    text = "\n".join(lines).strip()
    return TextExtractionResult(
        full_text=text,
        pages=[ExtractedPageText(page_number=1, text=text, method="csv_direct")],
        method="csv_direct",
        page_count=1,
        warnings=[] if text else ["CSV file contains no readable text rows."],
    )


def _extract_image(content: bytes, tesseract_cmd: str) -> TextExtractionResult:
    pytesseract = _configure_tesseract(tesseract_cmd)
    from PIL import Image, ImageOps

    image = Image.open(io.BytesIO(content))
    image = ImageOps.exif_transpose(image)
    text = (pytesseract.image_to_string(image) or "").strip()
    warnings: list[str] = []
    if not text:
        warnings.append("OCR completed but no readable text was detected in the image.")
    return TextExtractionResult(
        full_text=text,
        pages=[ExtractedPageText(page_number=1, text=text, method="image_ocr")],
        method="image_ocr",
        page_count=1,
        warnings=warnings,
    )


def _extract_pdf_with_pypdf(content: bytes, max_pages: int = 10) -> TextExtractionResult:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    total_pages = len(reader.pages)
    warnings: list[str] = []
    if total_pages > max_pages:
        warnings.append(
            f"PDF has {total_pages} pages; only the first {max_pages} pages were processed for cost control."
        )

    pages_out: list[ExtractedPageText] = []
    for i in range(min(total_pages, max_pages)):
        text = (reader.pages[i].extract_text() or "").strip()
        pages_out.append(ExtractedPageText(page_number=i + 1, text=text, method="pdf_native"))

    combined = "\n\n".join(
        f"--- PAGE {p.page_number} ---\n{p.text}" for p in pages_out if p.text
    ).strip()
    if not combined:
        warnings.append(
            "No embedded text found in PDF. Scanned PDFs require PyMuPDF and Tesseract OCR."
        )

    return TextExtractionResult(
        full_text=combined,
        pages=pages_out,
        method="pdf_native",
        page_count=total_pages,
        warnings=warnings,
    )


def _extract_pdf(content: bytes, tesseract_cmd: str, max_pages: int = 10) -> TextExtractionResult:
    try:
        import fitz  # PyMuPDF
    except (ImportError, OSError):
        # Graceful fallback to pure-Python pypdf when PyMuPDF is unavailable or blocked by OS policy
        return _extract_pdf_with_pypdf(content, max_pages=max_pages)

    doc = fitz.open(stream=content, filetype="pdf")
    total_pages = len(doc)
    warnings: list[str] = []
    if total_pages > max_pages:
        warnings.append(
            f"PDF has {total_pages} pages; only the first {max_pages} pages were processed for cost control."
        )

    pages_out: list[ExtractedPageText] = []
    used_ocr = False
    pytesseract_mod: Any = None

    for i in range(min(total_pages, max_pages)):
        page = doc[i]
        native_text = (page.get_text("text") or "").strip()
        if len(native_text) >= 40:
            pages_out.append(
                ExtractedPageText(page_number=i + 1, text=native_text, method="pdf_native")
            )
            continue

        # Scanned/image-only page fallback -> Tesseract OCR
        if pytesseract_mod is None:
            pytesseract_mod = _configure_tesseract(tesseract_cmd)
        from PIL import Image

        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        ocr_text = (pytesseract_mod.image_to_string(img) or "").strip()
        used_ocr = True
        pages_out.append(
            ExtractedPageText(page_number=i + 1, text=ocr_text, method="pdf_ocr")
        )

    doc.close()
    combined = "\n\n".join(
        f"--- PAGE {p.page_number} ---\n{p.text}" for p in pages_out if p.text
    ).strip()

    method = "pdf_ocr" if used_ocr else "pdf_native"
    if not combined:
        warnings.append("No text could be extracted from the PDF.")

    return TextExtractionResult(
        full_text=combined,
        pages=pages_out,
        method=method,
        page_count=total_pages,
        warnings=warnings,
    )


def extract_text_from_document(
    content: bytes,
    mime_type: str,
    tesseract_cmd: str,
    max_pages: int = 10,
) -> TextExtractionResult:
    """Dispatch document bytes to direct CSV parser, native PDF/OCR, or image OCR."""
    mt = mime_type.lower().split(";")[0].strip()
    if mt == "text/csv":
        return _extract_csv(content)
    if mt == "application/pdf":
        return _extract_pdf(content, tesseract_cmd=tesseract_cmd, max_pages=max_pages)
    if mt.startswith("image/"):
        return _extract_image(content, tesseract_cmd=tesseract_cmd)
    raise ValueError(f"Unsupported MIME type for text extraction: {mime_type}")
