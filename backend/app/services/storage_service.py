import hashlib
import io
import logging
import os
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from fastapi import UploadFile, status

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}
EXTENSION_TO_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_MIME_TYPES = set(EXTENSION_TO_MIME.values())

CHUNK_SIZE_BYTES = 64 * 1024
MAX_DOCX_ENTRIES = 500
MAX_DOCX_TOTAL_UNCOMPRESSED_BYTES = 25 * 1024 * 1024
MAX_DOCX_DOCUMENT_XML_BYTES = 10 * 1024 * 1024
MAX_DOCX_COMPRESSION_RATIO = 100.0
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\- ()]+")


def get_max_upload_bytes() -> int:
    return get_settings().MAX_UPLOAD_SIZE_MB * 1024 * 1024


def resolve_upload_root() -> Path:
    """Resolve and ensure the configured upload directory exists."""
    root = Path(get_settings().UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def validate_stored_path(candidate_path: str | Path) -> Path:
    """Ensure a file path resolves strictly inside the configured upload directory."""
    upload_root = resolve_upload_root()
    resolved = Path(candidate_path).resolve()
    if not resolved.is_relative_to(upload_root):
        raise AppError(
            message="Invalid storage path outside configured upload directory.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_storage_path",
        )
    return resolved


def sanitize_display_filename(raw_filename: str | None) -> tuple[str, str]:
    """Validate extension and return (sanitized_display_name, lowercase_extension)."""
    if not raw_filename:
        raise AppError(
            message="Filename is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="missing_filename",
        )

    leaf = Path(raw_filename.replace("\\", "/")).name.strip()
    if not leaf or leaf in {".", ".."}:
        raise AppError(
            message="Invalid filename.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_filename",
        )

    ext = Path(leaf).suffix.lower()
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        raise AppError(
            message="Unsupported file extension. Only PDF and DOCX resumes are allowed.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="unsupported_file_type",
        )

    cleaned = SAFE_FILENAME_RE.sub("_", leaf)[:200].strip("._ ")
    if not cleaned or Path(cleaned).suffix.lower() != ext:
        cleaned = f"resume{ext}"
    return cleaned, ext


def validate_declared_mime(content_type: str | None, ext: str) -> str:
    """Validate that the uploaded MIME header matches the allowed extension."""
    expected_mime = EXTENSION_TO_MIME[ext]
    normalized = (content_type or "").split(";")[0].strip().lower()
    if normalized not in ALLOWED_MIME_TYPES or normalized != expected_mime:
        raise AppError(
            message="Declared MIME type does not match the uploaded file extension.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_mime_type",
        )
    return expected_mime


async def read_upload_chunks(file: UploadFile, max_bytes: int) -> bytes:
    """Read upload stream in chunks while enforcing size bounds."""
    total = 0
    chunks: list[bytes] = []
    while True:
        chunk = await file.read(CHUNK_SIZE_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            max_mb = get_settings().MAX_UPLOAD_SIZE_MB
            raise AppError(
                message=f"File exceeds maximum allowed size of {max_mb} MB.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                code="file_too_large",
            )
        chunks.append(chunk)

    if total == 0:
        raise AppError(
            message="Uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="empty_file",
        )
    return b"".join(chunks)


def validate_pdf_bytes(data: bytes) -> None:
    """Verify PDF magic signature and end-of-file marker."""
    if not data.startswith(b"%PDF-"):
        raise AppError(
            message="Invalid PDF file signature.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_pdf",
        )
    if b"%%EOF" not in data[-2048:]:
        raise AppError(
            message="Corrupted or truncated PDF file.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="corrupted_pdf",
        )


def _is_safe_zip_member(member_name: str) -> bool:
    if not member_name or member_name.startswith(("/", "\\")) or ":" in member_name:
        return False
    parts = Path(member_name.replace("\\", "/")).parts
    return ".." not in parts


def validate_docx_bytes(data: bytes) -> None:
    """Inspect DOCX ZIP archive, reject encryption/zip-bombs, and validate word/document.xml."""
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        raise AppError(
            message=(
                "Encrypted or legacy Office files are not supported. "
                "Upload an unencrypted DOCX."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
            code="encrypted_docx",
        )
    if not data.startswith(b"PK\x03\x04"):
        raise AppError(
            message="Invalid DOCX file signature.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_docx",
        )

    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            infos = zf.infolist()
            if not infos or len(infos) > MAX_DOCX_ENTRIES:
                raise AppError(
                    message="Invalid or overly complex DOCX archive.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_docx_archive",
                )

            total_uncompressed = 0
            has_document_xml = False
            for info in infos:
                if info.flag_bits & 0x1:
                    raise AppError(
                        message="Encrypted DOCX archives are not supported.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="encrypted_docx",
                    )
                if not _is_safe_zip_member(info.filename):
                    raise AppError(
                        message="DOCX archive contains unsafe entry paths.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="unsafe_docx_entry",
                    )
                if info.file_size < 0 or info.compress_size < 0:
                    raise AppError(
                        message="Corrupted DOCX archive entry.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="corrupted_docx",
                    )
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_DOCX_TOTAL_UNCOMPRESSED_BYTES:
                    raise AppError(
                        message="DOCX uncompressed content exceeds safety limits.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="docx_size_limit_exceeded",
                    )
                if info.file_size > 4096:
                    ratio = info.file_size / max(info.compress_size, 1)
                    if ratio > MAX_DOCX_COMPRESSION_RATIO:
                        raise AppError(
                            message="DOCX archive failed compression ratio safety check.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                            code="docx_ratio_exceeded",
                        )
                if info.filename == "word/document.xml":
                    has_document_xml = True

            if not has_document_xml:
                raise AppError(
                    message="DOCX file is missing required word/document.xml content.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_docx_structure",
                )

            doc_info = zf.getinfo("word/document.xml")
            if doc_info.file_size == 0 or doc_info.file_size > MAX_DOCX_DOCUMENT_XML_BYTES:
                raise AppError(
                    message="DOCX word/document.xml size is invalid.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_docx_structure",
                )

            with zf.open(doc_info, "r") as doc_stream:
                xml_bytes = doc_stream.read(MAX_DOCX_DOCUMENT_XML_BYTES + 1)

            if len(xml_bytes) > MAX_DOCX_DOCUMENT_XML_BYTES or len(xml_bytes) == 0:
                raise AppError(
                    message="DOCX word/document.xml content size is invalid.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="invalid_docx_structure",
                )
            upper_xml = xml_bytes.upper()
            if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
                raise AppError(
                    message="DOCX XML contains disallowed entity declarations.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="unsafe_docx_xml",
                )
            try:
                ET.fromstring(xml_bytes)
            except ET.ParseError as exc:
                raise AppError(
                    message="Corrupted DOCX XML content.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="corrupted_docx",
                ) from exc
    except zipfile.BadZipFile as exc:
        raise AppError(
            message="Corrupted or invalid DOCX archive.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="corrupted_docx",
        ) from exc
    except RuntimeError as exc:
        raise AppError(
            message="Encrypted or unreadable DOCX archive.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="encrypted_docx",
        ) from exc
    except zipfile.LargeZipFile as exc:
        raise AppError(
            message="DOCX archive exceeds ZIP64 limits.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_docx",
        ) from exc


def validate_resume_content(data: bytes, ext: str) -> None:
    if ext == ".pdf":
        validate_pdf_bytes(data)
    elif ext == ".docx":
        validate_docx_bytes(data)
    else:
        raise AppError(
            message="Unsupported file format.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="unsupported_file_type",
        )


def allocate_user_storage_path(user_id: uuid.UUID, ext: str) -> Path:
    """Create a collision-free UUID target path strictly inside UPLOAD_DIR/<user_id>/."""
    upload_root = resolve_upload_root()
    user_dir = (upload_root / str(user_id)).resolve()
    validate_stored_path(user_dir)
    user_dir.mkdir(parents=True, exist_ok=True)
    target = (user_dir / f"{uuid.uuid4()}{ext}").resolve()
    return validate_stored_path(target)


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_bytes_exclusively(target_path: Path, data: bytes) -> None:
    """Validate path containment and write file exclusively to disk."""
    validated = validate_stored_path(target_path)
    fd = os.open(str(validated), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
    except Exception:
        safe_delete_file(validated)
        raise


def safe_delete_file(storage_path: str | Path) -> bool:
    """Safely delete a stored file within UPLOAD_DIR; log and return False on OS failure."""
    try:
        validated = validate_stored_path(storage_path)
    except AppError as exc:
        logger.error("Refused file deletion outside upload root: %s", exc.message)
        return False

    try:
        validated.unlink()
        return True
    except FileNotFoundError:
        return True
    except OSError as exc:
        logger.error("Failed to remove stored resume file %s: %s", validated, exc)
        return False
