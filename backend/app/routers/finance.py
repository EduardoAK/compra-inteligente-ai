from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Budget, Invoice
from app.routers.system import _get_or_seed_user
from app.schemas.finance import BudgetStatusOut, BudgetUpdateRequest, FinanceSummaryResponse
from app.services.finance_engine import (
    build_budget_status,
    compute_finance_summary,
    current_month_ref,
    get_or_create_budget,
    to_brt,
)

router = APIRouter(prefix="/api/v1/finance", tags=["Controle Financeiro"])


@router.get("/summary", response_model=FinanceSummaryResponse)
def get_finance_summary(
    month_ref: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
) -> FinanceSummaryResponse:
    user = _get_or_seed_user(db)
    return compute_finance_summary(db, user, month_ref=month_ref)


@router.get("/budget", response_model=BudgetStatusOut)
def get_budget(
    month_ref: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
) -> BudgetStatusOut:
    user = _get_or_seed_user(db)
    target_month = month_ref or current_month_ref()
    budget = get_or_create_budget(db, user, target_month)
    invoices = db.scalars(select(Invoice).where(Invoice.user_id == user.id)).all()
    spent = sum(
        inv.total_amount for inv in invoices if to_brt(inv.purchased_at).strftime("%Y-%m") == target_month
    )
    return build_budget_status(budget, spent)


@router.put("/budget", response_model=BudgetStatusOut)
def update_budget(
    payload: BudgetUpdateRequest,
    db: Session = Depends(get_db),
) -> BudgetStatusOut:
    user = _get_or_seed_user(db)
    budget = db.scalar(
        select(Budget).where(Budget.user_id == user.id, Budget.month_ref == payload.month_ref)
    )
    if budget is None:
        budget = Budget(
            user_id=user.id,
            month_ref=payload.month_ref,
            limit_amount=round(payload.limit_amount, 2),
            alert_threshold_pct=round(payload.alert_threshold_pct, 2),
        )
        db.add(budget)
    else:
        budget.limit_amount = round(payload.limit_amount, 2)
        budget.alert_threshold_pct = round(payload.alert_threshold_pct, 2)

    db.commit()
    db.refresh(budget)

    invoices = db.scalars(select(Invoice).where(Invoice.user_id == user.id)).all()
    spent = sum(
        inv.total_amount for inv in invoices if to_brt(inv.purchased_at).strftime("%Y-%m") == payload.month_ref
    )
    return build_budget_status(budget, spent)
