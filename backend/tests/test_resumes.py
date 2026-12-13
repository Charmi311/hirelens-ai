import io
import zipfile
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import limiter
from app.services import resume_service, storage_service

PDF_SAMPLE = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def build_valid_docx(
    document_xml: bytes = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        b"<w:body><w:p><w:r><w:t>Resume</w:t></w:r></w:p></w:body></w:document>"
    ),
    extra_entries: dict[str, bytes] | None = None,
    include_document_xml: bool = True,
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", b'<?xml version="1.0"?><Types/>')
        if include_document_xml:
            zf.writestr("word/document.xml", document_xml)
        if extra_entries:
            for name, content in extra_entries.items():
                zf.writestr(name, content)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    limiter._storage.reset()
    yield tmp_path
    get_settings.cache_clear()


async def register_and_get_headers(client: AsyncClient, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Test Student",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_pdf_upload_list_get_metadata_privacy_and_delete(
    client: AsyncClient,
    isolated_upload_dir: Path,
) -> None:
    headers = await register_and_get_headers(client, "resume1@dau.ac.in")

    upload_res = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("../../charmi_resume.pdf", PDF_SAMPLE, PDF_MIME)},
    )
    assert upload_res.status_code == 201
    body = upload_res.json()
    assert body["original_filename"] == "charmi_resume.pdf"
    assert body["mime_type"] == PDF_MIME
    assert body["file_size_bytes"] == len(PDF_SAMPLE)
    assert len(body["content_hash"]) == 64
    assert "storage_path" not in body
    assert "extracted_text" not in body

    stored_files = list(isolated_upload_dir.rglob("*.pdf"))
    assert len(stored_files) == 1
    assert stored_files[0].read_bytes() == PDF_SAMPLE

    list_res = await client.get("/api/v1/resumes", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert "storage_path" not in list_res.json()["items"][0]

    resume_id = body["id"]
    get_res = await client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == resume_id
    assert "storage_path" not in get_res.json()

    del_res = await client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert del_res.status_code == 200
    assert list(isolated_upload_dir.rglob("*.pdf")) == []

    missing_res = await client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert missing_res.status_code == 404


@pytest.mark.asyncio
async def test_docx_upload_succeeds(client: AsyncClient, isolated_upload_dir: Path) -> None:
    headers = await register_and_get_headers(client, "docx@dau.ac.in")
    docx_bytes = build_valid_docx()

    res = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("cv.docx", docx_bytes, DOCX_MIME)},
    )
    assert res.status_code == 201
    assert res.json()["mime_type"] == DOCX_MIME
    assert len(list(isolated_upload_dir.rglob("*.docx"))) == 1


@pytest.mark.asyncio
async def test_rejects_invalid_extensions_mime_empty_and_fake_pdf(client: AsyncClient) -> None:
    headers = await register_and_get_headers(client, "invalid@dau.ac.in")

    bad_ext = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["code"] == "unsupported_file_type"

    bad_mime = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("cv.pdf", PDF_SAMPLE, "text/plain")},
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["code"] == "invalid_mime_type"

    empty = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("empty.pdf", b"", PDF_MIME)},
    )
    assert empty.status_code == 400
    assert empty.json()["code"] == "empty_file"

    fake_pdf = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("fake.pdf", b"MZ-not-a-pdf-file", PDF_MIME)},
    )
    assert fake_pdf.status_code == 400
    assert fake_pdf.json()["code"] == "invalid_pdf"

    truncated_pdf = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("trunc.pdf", b"%PDF-1.4\nmissing-eof", PDF_MIME)},
    )
    assert truncated_pdf.status_code == 400
    assert truncated_pdf.json()["code"] == "corrupted_pdf"


def test_docx_security_validations() -> None:
    # Corrupted zip
    with pytest.raises(AppError, match="Corrupted"):
        storage_service.validate_docx_bytes(b"PK\x03\x04corrupted")

    # Legacy/encrypted OLE2 Office container
    with pytest.raises(AppError, match="Encrypted"):
        storage_service.validate_docx_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 32)

    # Missing word/document.xml
    no_doc = build_valid_docx(include_document_xml=False)
    with pytest.raises(AppError, match=r"word/document\.xml"):
        storage_service.validate_docx_bytes(no_doc)

    # Path traversal archive member
    traversal_zip = build_valid_docx(extra_entries={"../evil.txt": b"bad"})
    with pytest.raises(AppError, match="unsafe entry"):
        storage_service.validate_docx_bytes(traversal_zip)

    # Disallowed XML DOCTYPE/ENTITY
    xxe_docx = build_valid_docx(
        document_xml=b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "boom">]><w:doc/>'
    )
    with pytest.raises(AppError, match="disallowed entity"):
        storage_service.validate_docx_bytes(xxe_docx)

    # Malformed XML
    bad_xml_docx = build_valid_docx(document_xml=b"<w:document><unclosed></w:document>")
    with pytest.raises(AppError, match="Corrupted DOCX XML"):
        storage_service.validate_docx_bytes(bad_xml_docx)

    # Encrypted ZIP entry flag bit in Central Directory (PK\x01\x02, flag_bits at +8)
    raw = bytearray(build_valid_docx())
    cd_offset = raw.index(b"PK\x01\x02")
    raw[cd_offset + 8] |= 0x01
    with pytest.raises(AppError, match="Encrypted DOCX"):
        storage_service.validate_docx_bytes(bytes(raw))

    # Zip bomb compression ratio (> 100x)
    bomb_docx = build_valid_docx(extra_entries={"word/media.bin": b"\x00" * (2 * 1024 * 1024)})
    with pytest.raises(AppError, match="compression ratio"):
        storage_service.validate_docx_bytes(bomb_docx)


@pytest.mark.asyncio
async def test_upload_size_limit_and_content_length_protection(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = await register_and_get_headers(client, "limit@dau.ac.in")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    get_settings.cache_clear()

    oversized = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 100)) + b"\n%%EOF"
    res = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("big.pdf", oversized, PDF_MIME)},
    )
    assert res.status_code == 413

    early_reject = await client.post(
        "/api/v1/resumes/upload",
        headers={**headers, "Content-Length": str(10 * 1024 * 1024)},
        content=b"ignored",
    )
    assert early_reject.status_code == 413


def test_path_containment_blocks_outside_upload_root(isolated_upload_dir: Path) -> None:
    outside = isolated_upload_dir.parent / "outside.pdf"
    with pytest.raises(AppError, match="Invalid storage path"):
        storage_service.validate_stored_path(outside)
    assert storage_service.safe_delete_file(outside) is False


@pytest.mark.asyncio
async def test_cross_user_isolation_and_auth_required(client: AsyncClient) -> None:
    unauth = await client.get("/api/v1/resumes")
    assert unauth.status_code == 401

    user_a_headers = await register_and_get_headers(client, "usera@dau.ac.in")
    user_b_headers = await register_and_get_headers(client, "userb@dau.ac.in")

    upload_res = await client.post(
        "/api/v1/resumes/upload",
        headers=user_a_headers,
        files={"file": ("a_resume.pdf", PDF_SAMPLE, PDF_MIME)},
    )
    assert upload_res.status_code == 201
    resume_id = upload_res.json()["id"]

    b_list = await client.get("/api/v1/resumes", headers=user_b_headers)
    assert b_list.status_code == 200
    assert b_list.json()["total"] == 0

    b_get = await client.get(f"/api/v1/resumes/{resume_id}", headers=user_b_headers)
    assert b_get.status_code == 404

    b_del = await client.delete(f"/api/v1/resumes/{resume_id}", headers=user_b_headers)
    assert b_del.status_code == 404

    a_get = await client.get(f"/api/v1/resumes/{resume_id}", headers=user_a_headers)
    assert a_get.status_code == 200


@pytest.mark.asyncio
async def test_upload_db_failure_cleans_file_and_delete_handles_fs_failure(
    client: AsyncClient,
    db_session: AsyncSession,
    isolated_upload_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = await register_and_get_headers(client, "cleanup@dau.ac.in")

    # 1. Simulate DB commit failure during upload -> disk file must be cleaned up
    async def fail_commit() -> None:
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(db_session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Simulated DB commit failure"):
        await client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": ("rollback.pdf", PDF_SAMPLE, PDF_MIME)},
        )
    monkeypatch.undo()
    assert list(isolated_upload_dir.rglob("*.pdf")) == []

    # 2. Upload succeeds, then simulate filesystem failure on delete -> DB delete still commits
    up = await client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("locked.pdf", PDF_SAMPLE, PDF_MIME)},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    monkeypatch.setattr(resume_service, "safe_delete_file", lambda _path: False)
    del_res = await client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert del_res.status_code == 200

    after_get = await client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert after_get.status_code == 404
