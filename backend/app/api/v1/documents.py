"""Document upload router with extension, MIME, magic-byte, and size enforcement."""
from __future__ import annotations

import os
from datetime import date
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_non_viewer
from app.core.rate_limit import limit_requests
from app.db.models import UploadedDocument, User
from app.db.session import get_db
from app.services.audit_service import log_audit
from app.services.documents_service import extract_text_from_upload, store_uploaded_bytes
from app.services.memory_service import ingest_interaction
from app.services.scope_service import assert_deal_access

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", dependencies=[Depends(limit_requests("upload"))])
async def upload_document(
    deal_id: int = Form(...),
    date_str: date = Form(..., alias="date"),
    file: UploadFile = File(...),
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    deal = assert_deal_access(db, deal_id, user)
    orig_name = os.path.basename(file.filename or "upload.txt")
    data = await file.read()

    ext, text = extract_text_from_upload(orig_name, file.content_type, data)
    sha, stored_path = store_uploaded_bytes(ext, data)

    # Untrusted file text is treated strictly as data inside ingest_interaction
    ingest_res = ingest_interaction(
        db,
        deal=deal,
        interaction_date=date_str,
        source_type="document",
        source_name=orig_name,
        raw_text=text,
        user=user,
    )

    doc = UploadedDocument(
        deal_id=deal.id,
        interaction_id=ingest_res.get("interaction_id"),
        original_filename=orig_name,
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=len(data),
        sha256=sha,
        stored_path=stored_path,
        parse_status="duplicate" if ingest_res.get("duplicate") else "parsed",
        uploaded_by=user.id,
    )
    db.add(doc)
    log_audit(
        db,
        user=user,
        action="upload_document",
        entity="uploaded_document",
        entity_id=orig_name,
        after_summary={"deal_id": deal.id, "size_bytes": len(data), "duplicate": ingest_res.get("duplicate")},
    )
    db.commit()
    db.refresh(doc)

    return {
        "document_id": doc.id,
        "filename": orig_name,
        "size_bytes": len(data),
        "parse_status": doc.parse_status,
        **ingest_res,
    }


@router.get("")
def list_documents(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    docs = db.scalars(
        select(UploadedDocument).where(UploadedDocument.deal_id == deal_id).order_by(UploadedDocument.id.desc())
    ).all()
    return [
        {
            "id": d.id,
            "deal_id": d.deal_id,
            "interaction_id": d.interaction_id,
            "original_filename": d.original_filename,
            "mime_type": d.mime_type,
            "size_bytes": d.size_bytes,
            "parse_status": d.parse_status,
            "created_at": d.created_at,
        }
        for d in docs
    ]
