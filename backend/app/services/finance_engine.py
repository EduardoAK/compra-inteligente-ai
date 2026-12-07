from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import (
    Budget,
    Category,
    Invoice,
    PriceHistory,
    User,
)
from app.schemas.finance import (
    BudgetStatusOut,
    CategorySpendOut,
    EstablishmentSpendOut,
    FinanceSummaryResponse,
    MonthlyComparisonOut,
    PriceComparisonOut,
    TopProductOut,
)

BRT_TZ = timezone(timedelta(hours=-3))


def to_brt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).astimezone(BRT_TZ)
    return dt.astimezone(BRT_TZ)


def current_month_ref(now: datetime | None = None) -> str:
    ref = to_brt(now or datetime.now(timezone.utc))
    return ref.strftime("%Y-%m")


def previous_month_ref(month_ref: str) -> str:
    year, month = map(int, month_ref.split("-"))
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def get_or_create_budget(db: Session, user: User, month_ref: str) -> Budget:
    budget = db.scalar(
        select(Budget).where(Budget.user_id == user.id, Budget.month_ref == month_ref)
    )
    if budget is None:
        budget = Budget(
            user_id=user.id,
            month_ref=month_ref,
            limit_amount=user.default_monthly_budget,
            alert_threshold_pct=user.alert_threshold_pct,
        )
        db.add(budget)
        db.commit()
        db.refresh(budget)
    return budget


def build_budget_status(budget: Budget, spent_amount: float) -> BudgetStatusOut:
    limit = max(budget.limit_amount, 0.01)
    used_pct = round((spent_amount / limit) * 100, 1)
    remaining = round(budget.limit_amount - spent_amount, 2)

    if used_pct >= 100.0:
        status = "excedido"
        alert_message = (
            f"Orçamento excedido em R$ {abs(remaining):.2f} ({used_pct:.1f}% do limite de R$ {limit:.2f})."
        )
    elif used_pct >= budget.alert_threshold_pct:
        status = "alerta"
        alert_message = (
            f"Atenção: você já utilizou {used_pct:.1f}% do orçamento mensal "
            f"(restam R$ {remaining:.2f})."
        )
    else:
        status = "ok"
        alert_message = (
            f"Orçamento sob controle: {used_pct:.1f}% utilizado (restam R$ {remaining:.2f})."
        )

    return BudgetStatusOut(
        month_ref=budget.month_ref,
        limit_amount=round(budget.limit_amount, 2),
        spent_amount=round(spent_amount, 2),
        remaining_amount=remaining,
        used_pct=used_pct,
        alert_threshold_pct=budget.alert_threshold_pct,
        status=status,
        alert_message=alert_message,
    )


def compute_finance_summary(
    db: Session,
    user: User,
    month_ref: str | None = None,
    reference_now: datetime | None = None,
) -> FinanceSummaryResponse:
    now_brt = to_brt(reference_now or datetime.now(timezone.utc))
    target_month = month_ref or now_brt.strftime("%Y-%m")
    prev_month = previous_month_ref(target_month)

    invoices = db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .where(Invoice.user_id == user.id)
        .order_by(Invoice.purchased_at.desc())
    ).unique().all()

    categories_db = db.scalars(select(Category).where(Category.kind == "financial")).all()
    color_by_cat = {c.name: c.color_hex for c in categories_db}

    today_date = now_brt.date()
    week_start = today_date - timedelta(days=today_date.weekday())

    day_total = 0.0
    week_total = 0.0
    month_total = 0.0
    prev_month_total = 0.0
    total_all_time = 0.0
    month_invoices: list[Invoice] = []

    monthly_totals: dict[str, float] = defaultdict(float)
    monthly_counts: dict[str, int] = defaultdict(int)

    est_agg: dict[int, dict] = {}
    prod_agg: dict[int, dict] = {}
    cat_agg: dict[str, dict] = defaultdict(lambda: {"spent": 0.0, "count": 0})

    for inv in invoices:
        dt_brt = to_brt(inv.purchased_at)
        inv_date = dt_brt.date()
        inv_month = dt_brt.strftime("%Y-%m")

        total_all_time += inv.total_amount
        monthly_totals[inv_month] += inv.total_amount
        monthly_counts[inv_month] += 1

        if inv_date == today_date:
            day_total += inv.total_amount
        if week_start <= inv_date <= today_date:
            week_total += inv.total_amount
        if inv_month == prev_month:
            prev_month_total += inv.total_amount
        if inv_month == target_month:
            month_total += inv.total_amount
            month_invoices.append(inv)

        est = inv.establishment
        if est.id not in est_agg:
            est_agg[est.id] = {
                "establishment_id": est.id,
                "name": est.name,
                "cnpj": est.cnpj,
                "visit_count": 0,
                "total_spent": 0.0,
            }
        est_agg[est.id]["visit_count"] += 1
        est_agg[est.id]["total_spent"] += inv.total_amount

    # Agregações por categoria e produto (foco no mês selecionado; fallback para histórico se mês vazio)
    items_scope = month_invoices if month_invoices else invoices
    scope_total = sum(inv.total_amount for inv in items_scope)

    for inv in items_scope:
        for item in inv.items:
            cat_agg[item.financial_category]["spent"] += item.total_price
            cat_agg[item.financial_category]["count"] += 1

            pid = item.product_id
            if pid not in prod_agg:
                prod_agg[pid] = {
                    "product_id": pid,
                    "product_name": item.raw_description,
                    "financial_category": item.financial_category,
                    "total_quantity": 0.0,
                    "purchase_count": 0,
                    "total_spent": 0.0,
                    "unit_prices": [],
                }
            prod_agg[pid]["total_quantity"] += item.quantity
            prod_agg[pid]["purchase_count"] += 1
            prod_agg[pid]["total_spent"] += item.total_price
            prod_agg[pid]["unit_prices"].append(item.unit_price)

    category_breakdown: list[CategorySpendOut] = []
    denom = sum(v["spent"] for v in cat_agg.values()) or scope_total or 1.0
    for cat_name, data in sorted(cat_agg.items(), key=lambda kv: kv[1]["spent"], reverse=True):
        category_breakdown.append(
            CategorySpendOut(
                category=cat_name,
                total_spent=round(data["spent"], 2),
                percentage=round((data["spent"] / denom) * 100, 1),
                items_count=data["count"],
                color_hex=color_by_cat.get(cat_name, "#64748B"),
            )
        )

    top_products_list = [
        TopProductOut(
            product_id=v["product_id"],
            product_name=v["product_name"],
            financial_category=v["financial_category"],
            total_quantity=round(v["total_quantity"], 2),
            purchase_count=v["purchase_count"],
            total_spent=round(v["total_spent"], 2),
            avg_unit_price=round(sum(v["unit_prices"]) / len(v["unit_prices"]), 2),
        )
        for v in prod_agg.values()
    ]
    top_by_qty = sorted(top_products_list, key=lambda p: (p.purchase_count, p.total_quantity), reverse=True)[:10]
    top_by_spend = sorted(top_products_list, key=lambda p: p.total_spent, reverse=True)[:10]

    top_establishments = [
        EstablishmentSpendOut(
            establishment_id=v["establishment_id"],
            name=v["name"],
            cnpj=v["cnpj"],
            visit_count=v["visit_count"],
            total_spent=round(v["total_spent"], 2),
        )
        for v in sorted(est_agg.values(), key=lambda e: e["total_spent"], reverse=True)
    ]

    # Série mensal ordenada (inclui mês atual e anterior mesmo que zerados)
    budgets_all = {
        b.month_ref: b.limit_amount
        for b in db.scalars(select(Budget).where(Budget.user_id == user.id)).all()
    }
    months_keys = sorted(set(monthly_totals.keys()) | {target_month, prev_month})[-6:]
    monthly_series = [
        MonthlyComparisonOut(
            month_ref=m,
            total_spent=round(monthly_totals.get(m, 0.0), 2),
            invoice_count=monthly_counts.get(m, 0),
            budget_limit=round(budgets_all.get(m, user.default_monthly_budget), 2),
        )
        for m in months_keys
    ]

    budget = get_or_create_budget(db, user, target_month)
    budget_status = build_budget_status(budget, month_total)

    month_change_pct: float | None = None
    if prev_month_total > 0:
        month_change_pct = round(((month_total - prev_month_total) / prev_month_total) * 100, 1)

    avg_ticket = round(month_total / len(month_invoices), 2) if month_invoices else (
        round(total_all_time / len(invoices), 2) if invoices else 0.0
    )

    # Comparação de preços entre compras registradas
    price_rows = db.scalars(
        select(PriceHistory)
        .options(joinedload(PriceHistory.product), joinedload(PriceHistory.establishment))
        .order_by(PriceHistory.recorded_at.asc(), PriceHistory.id.asc())
    ).all()
    by_product_prices: dict[int, list[PriceHistory]] = defaultdict(list)
    for row in price_rows:
        by_product_prices[row.product_id].append(row)

    price_comparisons: list[PriceComparisonOut] = []
    for pid, records in by_product_prices.items():
        if len(records) < 2:
            continue
        min_rec = min(records, key=lambda r: r.unit_price)
        max_rec = max(records, key=lambda r: r.unit_price)
        latest_rec = records[-1]
        variation_pct = (
            round(((max_rec.unit_price - min_rec.unit_price) / min_rec.unit_price) * 100, 1)
            if min_rec.unit_price > 0
            else 0.0
        )
        price_comparisons.append(
            PriceComparisonOut(
                product_id=pid,
                product_name=latest_rec.product.display_name,
                min_price=round(min_rec.unit_price, 2),
                max_price=round(max_rec.unit_price, 2),
                latest_price=round(latest_rec.unit_price, 2),
                variation_pct=variation_pct,
                cheapest_establishment=min_rec.establishment.name,
                latest_establishment=latest_rec.establishment.name,
                records_count=len(records),
            )
        )
    price_comparisons.sort(key=lambda c: c.variation_pct, reverse=True)

    return FinanceSummaryResponse(
        month_ref=target_month,
        day_total=round(day_total, 2),
        week_total=round(week_total, 2),
        month_total=round(month_total, 2),
        previous_month_total=round(prev_month_total, 2),
        month_change_pct=month_change_pct,
        total_all_time=round(total_all_time, 2),
        invoice_count_month=len(month_invoices),
        invoice_count_total=len(invoices),
        average_ticket=avg_ticket,
        budget=budget_status,
        category_breakdown=category_breakdown,
        monthly_series=monthly_series,
        top_products_by_quantity=top_by_qty,
        top_products_by_spend=top_by_spend,
        top_establishments=top_establishments,
        price_comparisons=price_comparisons,
    )
