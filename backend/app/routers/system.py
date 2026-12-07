from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.seed import seed_initial_data
from app.models.entities import Budget, Category, User
from app.schemas.system import CategoriesResponse, CategoryOut, UserSettingsOut, UserSettingsUpdate

router = APIRouter(prefix="/api/v1", tags=["Sistema e Configurações"])


def _get_or_seed_user(db: Session) -> User:
    user = db.scalar(select(User).order_by(User.id.asc()))
    if user is None:
        user = seed_initial_data(db)
    return user


@router.get("/categories", response_model=CategoriesResponse)
def list_categories(db: Session = Depends(get_db)) -> CategoriesResponse:
    categories = db.scalars(select(Category).order_by(Category.id.asc())).all()
    if not categories:
        seed_initial_data(db)
        categories = db.scalars(select(Category).order_by(Category.id.asc())).all()

    financial = [CategoryOut.model_validate(c) for c in categories if c.kind == "financial"]
    nutritional = [CategoryOut.model_validate(c) for c in categories if c.kind == "nutritional"]
    return CategoriesResponse(financial=financial, nutritional=nutritional)


@router.get("/settings", response_model=UserSettingsOut)
def get_settings(db: Session = Depends(get_db)) -> UserSettingsOut:
    user = _get_or_seed_user(db)
    db_backend = "SQLite" if settings.database_url.startswith("sqlite") else "PostgreSQL"
    ai_configured = settings.ai_provider != "none" and bool(settings.ai_api_key.strip())
    return UserSettingsOut(
        user_name=user.name,
        default_monthly_budget=user.default_monthly_budget,
        alert_threshold_pct=user.alert_threshold_pct,
        ai_provider=settings.ai_provider,
        ai_configured=ai_configured,
        database_backend=db_backend,
    )


@router.put("/settings", response_model=UserSettingsOut)
def update_settings(payload: UserSettingsUpdate, db: Session = Depends(get_db)) -> UserSettingsOut:
    user = _get_or_seed_user(db)
    user.name = payload.user_name.strip()
    user.default_monthly_budget = round(payload.default_monthly_budget, 2)
    user.alert_threshold_pct = round(payload.alert_threshold_pct, 2)

    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    budget = db.scalar(select(Budget).where(Budget.user_id == user.id, Budget.month_ref == current_month))
    if budget is not None:
        budget.limit_amount = user.default_monthly_budget
        budget.alert_threshold_pct = user.alert_threshold_pct

    db.commit()
    db.refresh(user)
    return get_settings(db)
