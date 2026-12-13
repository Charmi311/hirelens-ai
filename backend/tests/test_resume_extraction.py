import io
import struct
import uuid
import zlib
from pathlib import Path

import docx
import pymupdf
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import limiter
from app.models.resume import Resume
from app.services import parser_service

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_text_pdf(text: str, encrypt_password: str | None = None) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    if encrypt_password:
        data = doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw=encrypt_password,
            user_pw=encrypt_password,
        )
    else:
        data = doc.tobytes()
    doc.close()
    return data


def _make_1x1_png() -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack("!I", len(payload)) + tag + payload + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw_scanline = b"\x00\xff\x00\x00"
    idat = zlib.compress(raw_scanline)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def make_image_only_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 150, 150), stream=_make_1x1_png())
    data = doc.tobytes()
    doc.close()
    return data


def make_vector_only_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(50, 50, 200, 100))
    data = doc.tobytes()
    doc.close()
    return data


def make_docx_bytes(with_tables: bool = True, empty: bool = False) -> bytes:
    document = docx.Document()
    if not empty:
        document.add_paragraph("Charmi   Kumbhani\t-\tMScIT")
        if with_tables:
            table = document.add_table(rows=3, cols=2)
            # Merged top row header across columns 0 and 1
            merged = table.cell(0, 0).merge(table.cell(0, 1))
            merged.text = "Skills Summary"
            # Distinct cells with repeated legitimate text ("Python")
            table.cell(1, 0).text = "Backend"
            table.cell(1, 1).text = "Python"
            table.cell(2, 0).text = "ML"
            table.cell(2, 1).text = "Python"
        document.add_paragraph("Projects: HireLens AI")
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    limiter._storage.reset()
    yield tmp_path
    get_settings.cache_clear()


async def register_user(client: AsyncClient, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Extractor Tester"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.mark.asyncio
async def test_valid_pdf_extraction_persists_and_hides_raw_text_from_metadata(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers = await register_user(client, "pdf_extract@dau.ac.in")
    pdf_bytes = make_text_pdf("Arjun Patel\n\nSkills:   Python,   FastAPI\nPostgreSQL 18")

    up = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("arjun.pdf", pdf_bytes, PDF_MIME)},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    ex = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=headers)
    assert ex.status_code == 200
    ex_body = ex.json()
    assert ex_body["resume_id"] == resume_id
    assert ex_body["extraction_status"] == "extracted"
    assert ex_body["extracted_char_count"] > 20
    assert ex_body["extracted_at"] is not None
    assert "extracted_text" not in ex_body
    assert "storage_path" not in ex_body

    # Metadata endpoints must never expose extracted_text or storage_path
    meta = await client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert meta.status_code == 200
    assert "extracted_text" not in meta.json()
    assert "storage_path" not in meta.json()

    # Verify normalized text persisted in DB
    db_resume = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(resume_id)))
    assert db_resume is not None
    assert db_resume.extracted_text is not None
    assert "Arjun Patel" in db_resume.extracted_text
    assert "Python, FastAPI" in db_resume.extracted_text


@pytest.mark.asyncio
async def test_docx_extraction_preserves_reading_order_and_handles_merged_cells(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers = await register_user(client, "docx_extract@dau.ac.in")
    docx_bytes = make_docx_bytes(with_tables=True, empty=False)

    up = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("charmi.docx", docx_bytes, DOCX_MIME)},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    ex = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=headers)
    assert ex.status_code == 200
    assert ex.json()["extraction_status"] == "extracted"

    db_resume = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(resume_id)))
    assert db_resume is not None and db_resume.extracted_text is not None
    text = db_resume.extracted_text

    # Reading order preserved: top paragraph -> table -> bottom paragraph
    idx_top = text.index("Charmi Kumbhani - MScIT")
    idx_table = text.index("Skills Summary")
    idx_bottom = text.index("Projects: HireLens AI")
    assert idx_top < idx_table < idx_bottom

    # Merged header appears once, while legitimate repeated text "Python" in 2 rows stays twice
    assert text.count("Skills Summary") == 1
    assert text.count("Python") == 2


@pytest.mark.asyncio
async def test_empty_and_scanned_and_vector_pdfs_preserve_previous_valid_text(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers = await register_user(client, "scanned@dau.ac.in")

    # 1. Empty DOCX
    up_empty_docx = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("empty.docx", make_docx_bytes(empty=True), DOCX_MIME)},
    )
    assert up_empty_docx.status_code == 201
    ex_empty_docx = await client.post(
        f"/api/v1/resumes/{up_empty_docx.json()['id']}/extract",
        headers=headers,
    )
    assert ex_empty_docx.status_code == 200
    assert ex_empty_docx.json()["extraction_status"] == "empty"
    assert ex_empty_docx.json()["extracted_char_count"] == 0
    assert ex_empty_docx.json()["extracted_at"] is None

    # 2. Vector-only PDF (no raster images) -> empty, NOT ocr_required
    up_vec = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("vector.pdf", make_vector_only_pdf(), PDF_MIME)},
    )
    ex_vec = await client.post(f"/api/v1/resumes/{up_vec.json()['id']}/extract", headers=headers)
    assert ex_vec.status_code == 200
    assert ex_vec.json()["extraction_status"] == "empty"

    # 3. Scanned image-only PDF -> ocr_required, preserves previously valid extracted_text
    up_scan = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("scan.pdf", make_image_only_pdf(), PDF_MIME)},
    )
    scan_id = up_scan.json()["id"]
    db_resume = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(scan_id)))
    assert db_resume is not None
    db_resume.extracted_text = "Previously Valid Text"
    await db_session.commit()

    ex_scan = await client.post(f"/api/v1/resumes/{scan_id}/extract", headers=headers)
    assert ex_scan.status_code == 200
    scan_body = ex_scan.json()
    assert scan_body["extraction_status"] == "ocr_required"
    assert scan_body["extracted_char_count"] == 0
    assert scan_body["extracted_at"] is None
    assert "OCR" in scan_body["message"]

    await db_session.refresh(db_resume)
    assert db_resume.extracted_text == "Previously Valid Text"


def test_corrupt_encrypted_and_unsupported_document_handling() -> None:
    with pytest.raises(AppError, match="Corrupted"):
        parser_service.extract_pdf_text(b"%PDF-1.4\ncorrupted-body\n%%EOF")

    encrypted_pdf = make_text_pdf("Secret Resume", encrypt_password="pass123")
    with pytest.raises(AppError, match="Encrypted"):
        parser_service.extract_pdf_text(encrypted_pdf)

    with pytest.raises(AppError, match="Corrupted"):
        parser_service.extract_docx_text(b"PK\x03\x04invalid-zip")

    with pytest.raises(AppError, match="Unsupported"):
        parser_service.detect_binary_format(b"NOT_PDF_OR_DOCX")


@pytest.mark.asyncio
async def test_missing_cross_user_tampered_path_and_db_failure(
    client: AsyncClient,
    db_session: AsyncSession,
    isolated_upload_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_a = await register_user(client, "owner_a@dau.ac.in")
    user_b = await register_user(client, "other_b@dau.ac.in")

    # Missing resume UUID -> 404
    missing = await client.post(f"/api/v1/resumes/{uuid.uuid4()}/extract", headers=user_a)
    assert missing.status_code == 404

    up = await client.post(
        "/api/v1/resumes/upload",
        headers=user_a,
        files={"file": ("valid.pdf", make_text_pdf("Owner Resume"), PDF_MIME)},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    # Cross-user access -> 404
    cross = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=user_b)
    assert cross.status_code == 404

    # DB commit failure -> rollback called cleanly
    async def fail_commit() -> None:
        raise RuntimeError("Simulated extract commit failure")

    monkeypatch.setattr(db_session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Simulated extract commit failure"):
        await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=user_a)
    monkeypatch.undo()

    # Storage path tampering -> 400 invalid_storage_path
    db_resume = await db_session.scalar(select(Resume).where(Resume.id == uuid.UUID(resume_id)))
    assert db_resume is not None
    original_path = db_resume.storage_path
    db_resume.storage_path = str(isolated_upload_dir.parent / "outside_secret.pdf")
    await db_session.commit()

    tampered = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=user_a)
    assert tampered.status_code == 400
    assert tampered.json()["code"] == "invalid_storage_path"

    # File missing on disk -> 404
    db_resume.storage_path = original_path
    await db_session.commit()
    Path(original_path).unlink()

    missing_file = await client.post(f"/api/v1/resumes/{resume_id}/extract", headers=user_a)
    assert missing_file.status_code == 404
    assert missing_file.json()["code"] == "resume_file_missing"
