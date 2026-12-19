"""Dashboard KPIs, detailed analytics charts, and CSV export router."""
from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.analytics_service import (
    compute_dashboard_kpis,
    compute_detailed_analytics,
    export_analytics_csv,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
def dashboard_kpis(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_dashboard_kpis(db, user, date_from=date_from, date_to=date_to)


@router.get("/detailed")
def detailed_analytics(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_detailed_analytics(db, user, date_from=date_from, date_to=date_to)


@router.get("/export")
def export_analytics(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = compute_detailed_analytics(db, user, date_from=date_from, date_to=date_to)
    csv_body = export_analytics_csv(data)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="dealmind-analytics.csv"'},
    )
