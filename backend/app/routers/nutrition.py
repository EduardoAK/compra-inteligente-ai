from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.system import _get_or_seed_user
from app.schemas.nutrition import NutritionSummaryResponse
from app.services.nutrition_engine import compute_nutrition_summary

router = APIRouter(prefix="/api/v1/nutrition", tags=["Análise Nutricional"])


@router.get("/summary", response_model=NutritionSummaryResponse)
def get_nutrition_summary(
    month_ref: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
) -> NutritionSummaryResponse:
    user = _get_or_seed_user(db)
    return compute_nutrition_summary(db, user, month_ref=month_ref)
