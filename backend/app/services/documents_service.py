"""Hardened document validation, safe storage outside web root, and text parsing."""
from __future__ import annotations

import hashlib
import io
import os
import uuid
from pathlib import Path
from fastapi import HTTPException

from app.core.config import settings

ALLOWED_EXTENSIONS = {"txt", "csv", "pdf", "docx"}

ALLOWED_MIME_PREFIXES = {
    "txt": ("text/plain", "application/octet-stream"),
    "csv": ("text/csv", "application/csv", "text/plain", "application/vnd.ms-excel", "application/octet-stream"),
    "pdf": ("application/pdf", "application/octet-stream"),
    "docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    ),
}


def validate_magic_bytes(ext: str, data: bytes) -> None:
    if ext == "pdf":
        if not data.lstrip().startswith(b"%PDF-"):
            raise HTTPException(status_code=422, detail="Could not read this file: invalid PDF signature")
    elif ext == "docx":
        if not data.startswith(b"PK\x03\x04"):
            raise HTTPException(status_code=422, detail="Could not read this file: invalid DOCX archive signature")
    elif ext in ("txt", "csv"):
        if b"\x00" in data[:4096]:
            raise HTTPException(status_code=422, detail="Binary content rejected for text/CSV upload")


def extract_text_from_upload(filename: str, content_type: str | None, data: bytes) -> tuple[str, str]:
    """Validate extension, MIME, size, and magic bytes, then safely extract text."""
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit",
        )

    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Use TXT, CSV, PDF or DOCX.",
        )

    if content_type:
        ct_low = content_type.split(";")[0].strip().lower()
        allowed = ALLOWED_MIME_PREFIXES[ext]
        if ct_low and ct_low not in allowed:
            raise HTTPException(
                status_code=415,
                detail=f"Content-Type '{ct_low}' does not match '.{ext}' file type.",
            )

    validate_magic_bytes(ext, data)

    if ext in ("txt", "csv"):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        if ext == "csv":
            import csv

            parsed_lines: list[str] = []
            for row in csv.reader(io.StringIO(text)):
                cells = [c.strip() for c in row if c and c.strip()]
                if not cells:
                    continue
                # If a CSV cell contains a speaker prefix like Customer:/Rep:, emit it directly
                speaker_cell = next(
                    (c for c in cells if c.lower().startswith(("customer:", "rep:"))),
                    None,
                )
                parsed_lines.append(speaker_cell if speaker_cell else " ".join(cells))
            text = "\n".join(parsed_lines)
        if not text.strip():
            raise HTTPException(status_code=422, detail="No text found in file")
        return ext, text

    if ext == "pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            if getattr(reader, "is_encrypted", False):
                raise HTTPException(
                    status_code=422,
                    detail="Encrypted PDF files are not supported. Please upload an unencrypted PDF.",
                )
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n".join(pages)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=422, detail="Could not read this file: corrupt or unreadable PDF")
        if not text.strip():
            raise HTTPException(
                status_code=422,
                detail="No extractable text found in PDF (scanned PDFs are not supported because OCR is disabled).",
            )
        return ext, text

    # docx
    try:
        import docx

        doc = docx.Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs if p.text]
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_txt:
                    parts.append(row_txt)
        text = "\n".join(parts)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=422, detail="Could not read this file: corrupt or unreadable DOCX")

    if not text.strip():
        raise HTTPException(status_code=422, detail="No text found in file")
    return ext, text


def store_uploaded_bytes(ext: str, data: bytes) -> tuple[str, str]:
    """Store uploaded file safely outside web root with randomized filename; return (sha256, path)."""
    sha = hashlib.sha256(data).hexdigest()
    upload_root = Path(settings.UPLOAD_DIR).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    target = upload_root / safe_name
    with open(target, "wb") as f:
        f.write(data)
    return sha, str(target)
