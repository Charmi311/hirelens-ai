import io
import re
from dataclasses import dataclass
from typing import Literal

import docx
import pymupdf
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.services.storage_service import (
    get_max_upload_bytes,
    validate_docx_bytes,
    validate_pdf_bytes,
    validate_stored_path,
)

ExtractionStatus = Literal["extracted", "ocr_required", "empty"]

MAX_PDF_PAGES = 100
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class ExtractionResult:
    status: ExtractionStatus
    text: str
    char_count: int
    page_count: int | None
    message: str


def normalize_extracted_text(raw_text: str) -> str:
    """Normalize whitespace while preserving paragraph and line boundaries."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines = [_HORIZONTAL_SPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    joined = _BLANK_LINES_RE.sub("\n\n", joined)
    return joined.strip()


def detect_binary_format(data: bytes) -> Literal["pdf", "docx"]:
    """Detect supported resume format strictly from file magic bytes."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "docx"
    raise AppError(
        message="Unsupported or unrecognized resume binary format.",
        status_code=status.HTTP_400_BAD_REQUEST,
        code="unsupported_file_type",
    )


def extract_pdf_text(data: bytes) -> ExtractionResult:
    """Extract readable text page-by-page from a PDF using PyMuPDF."""
    validate_pdf_bytes(data)

    doc = None
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        if doc.needs_pass or doc.is_encrypted:
            raise AppError(
                message="Encrypted or password-protected PDF files are not supported.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="encrypted_pdf",
            )
        if doc.page_count > MAX_PDF_PAGES:
            raise AppError(
                message=f"PDF exceeds maximum supported page count of {MAX_PDF_PAGES}.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="pdf_page_limit_exceeded",
            )
        if doc.page_count == 0:
            return ExtractionResult(
                status="empty",
                text="",
                char_count=0,
                page_count=0,
                message="PDF contains no pages.",
            )

        page_texts: list[str] = []
        embedded_image_count = 0
        for page in doc:
            page_text = page.get_text("text", sort=True) or ""
            if page_text.strip():
                page_texts.append(page_text)
            embedded_image_count += len(page.get_images(full=False))

        normalized = normalize_extracted_text("\n\n".join(page_texts))
        if normalized:
            return ExtractionResult(
                status="extracted",
                text=normalized,
                char_count=len(normalized),
                page_count=doc.page_count,
                message="Text extracted successfully from PDF.",
            )

        if embedded_image_count > 0:
            return ExtractionResult(
                status="ocr_required",
                text="",
                char_count=0,
                page_count=doc.page_count,
                message=(
                    "Scanned or image-based PDF detected. "
                    "OCR is not supported in this milestone."
                ),
            )

        return ExtractionResult(
            status="empty",
            text="",
            char_count=0,
            page_count=doc.page_count,
            message="No extractable text found in the PDF document.",
        )
    except AppError:
        raise
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise AppError(
            message="Corrupted or unreadable PDF document.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="corrupted_pdf",
        ) from exc
    finally:
        if doc is not None:
            doc.close()


def _extract_table_lines(table: Table) -> list[str]:
    """Extract table rows while deduplicating merged cells by XML node identity."""
    seen_tcs: set[int] = set()
    row_lines: list[str] = []
    for row in table.rows:
        cell_texts: list[str] = []
        for cell in row.cells:
            tc_id = id(cell._tc)
            if tc_id in seen_tcs:
                continue
            seen_tcs.add(tc_id)
            cell_text = normalize_extracted_text(cell.text)
            if cell_text:
                cell_texts.append(cell_text.replace("\n", " "))
        if cell_texts:
            row_lines.append(" | ".join(cell_texts))
    return row_lines


def extract_docx_text(data: bytes) -> ExtractionResult:
    """Validate DOCX archive and extract paragraphs and tables in reading order."""
    validate_docx_bytes(data)

    try:
        document = docx.Document(io.BytesIO(data))
    except (PackageNotFoundError, ValueError, OSError) as exc:
        raise AppError(
            message="Corrupted or unreadable DOCX document.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="corrupted_docx",
        ) from exc

    blocks: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            if text:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            blocks.extend(_extract_table_lines(table))

    normalized = normalize_extracted_text("\n\n".join(blocks))
    if not normalized:
        return ExtractionResult(
            status="empty",
            text="",
            char_count=0,
            page_count=None,
            message="No extractable text found in the DOCX document.",
        )

    return ExtractionResult(
        status="extracted",
        text=normalized,
        char_count=len(normalized),
        page_count=None,
        message="Text extracted successfully from DOCX.",
    )


def extract_resume_from_path(storage_path: str) -> ExtractionResult:
    """Re-validate stored path and size bounds, then parse the resume document."""
    validated_path = validate_stored_path(storage_path)
    if not validated_path.is_file():
        raise AppError(
            message="Stored resume file could not be found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_file_missing",
        )

    file_size = validated_path.stat().st_size
    if file_size == 0:
        raise AppError(
            message="Stored resume file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="empty_file",
        )
    if file_size > get_max_upload_bytes():
        max_mb = get_settings().MAX_UPLOAD_SIZE_MB
        raise AppError(
            message=f"Stored resume exceeds maximum allowed size of {max_mb} MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="file_too_large",
        )

    raw_bytes = validated_path.read_bytes()
    file_format = detect_binary_format(raw_bytes)
    if file_format == "pdf":
        return extract_pdf_text(raw_bytes)
    return extract_docx_text(raw_bytes)
