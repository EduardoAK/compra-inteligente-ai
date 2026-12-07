from pydantic import BaseModel, Field


class BudgetUpdateRequest(BaseModel):
    month_ref: str = Field(pattern=r"^\d{4}-\d{2}$")
    limit_amount: float = Field(gt=0, le=1_000_000)
    alert_threshold_pct: float = Field(default=80.0, ge=10, le=100)


class BudgetStatusOut(BaseModel):
    month_ref: str
    limit_amount: float
    spent_amount: float
    remaining_amount: float
    used_pct: float
    alert_threshold_pct: float
    status: str  # ok | alerta | excedido
    alert_message: str


class CategorySpendOut(BaseModel):
    category: str
    total_spent: float
    percentage: float
    items_count: int
    color_hex: str


class MonthlyComparisonOut(BaseModel):
    month_ref: str
    total_spent: float
    invoice_count: int
    budget_limit: float


class TopProductOut(BaseModel):
    product_id: int
    product_name: str
    financial_category: str
    total_quantity: float
    purchase_count: int
    total_spent: float
    avg_unit_price: float


class EstablishmentSpendOut(BaseModel):
    establishment_id: int
    name: str
    cnpj: str | None
    visit_count: int
    total_spent: float


class PriceComparisonOut(BaseModel):
    product_id: int
    product_name: str
    min_price: float
    max_price: float
    latest_price: float
    variation_pct: float
    cheapest_establishment: str
    latest_establishment: str
    records_count: int


class FinanceSummaryResponse(BaseModel):
    month_ref: str
    day_total: float
    week_total: float
    month_total: float
    previous_month_total: float
    month_change_pct: float | None
    total_all_time: float
    invoice_count_month: int
    invoice_count_total: int
    average_ticket: float
    budget: BudgetStatusOut
    category_breakdown: list[CategorySpendOut]
    monthly_series: list[MonthlyComparisonOut]
    top_products_by_quantity: list[TopProductOut]
    top_products_by_spend: list[TopProductOut]
    top_establishments: list[EstablishmentSpendOut]
    price_comparisons: list[PriceComparisonOut]
