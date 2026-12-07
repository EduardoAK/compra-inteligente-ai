from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import AIAnalysis
from app.routers.system import _get_or_seed_user
from app.schemas.analytics import SavedAnalysisHistoryOut, SmartAnalysisResponse
from app.services.insights_service import generate_smart_analysis

router = APIRouter(prefix="/api/v1/analytics", tags=["Inteligência Artificial e Relatórios"])


@router.get("/smart-report", response_model=SmartAnalysisResponse)
def get_smart_report(
    month_ref: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    save_snapshot: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> SmartAnalysisResponse:
    user = _get_or_seed_user(db)
    return generate_smart_analysis(db, user, month_ref=month_ref, persist=save_snapshot)


@router.post("/smart-report/save", response_model=SmartAnalysisResponse)
def save_smart_report_snapshot(
    month_ref: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
) -> SmartAnalysisResponse:
    user = _get_or_seed_user(db)
    return generate_smart_analysis(db, user, month_ref=month_ref, persist=True)


@router.get("/history", response_model=list[SavedAnalysisHistoryOut])
def list_saved_analyses(db: Session = Depends(get_db)) -> list[SavedAnalysisHistoryOut]:
    user = _get_or_seed_user(db)
    rows = db.scalars(
        select(AIAnalysis)
        .where(AIAnalysis.user_id == user.id)
        .order_by(AIAnalysis.created_at.desc(), AIAnalysis.id.desc())
        .limit(20)
    ).all()
    return [SavedAnalysisHistoryOut.model_validate(r) for r in rows]
