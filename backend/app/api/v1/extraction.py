"""Structured 15-field extraction preview endpoint."""
from __future__ import annotations

import datetime as dt
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.db.models import User
from app.services.memory_service import run_extraction_with_verification

router = APIRouter(prefix="/extraction", tags=["extraction"])


class ExtractionPreviewIn(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    source_name: str = Field(default="preview.txt", max_length=255)
    date: dt.date | None = None


@router.post("/preview")
def preview_extraction(body: ExtractionPreviewIn, _: User = Depends(get_current_user)):
    result, mode = run_extraction_with_verification(
        raw_text=body.text,
        source_name=body.source_name,
        default_date=(body.date or dt.date.today()).isoformat(),
    )
    return {"mode": mode, "result": result.model_dump()}
