from datetime import datetime
from pydantic import BaseModel

from app.schemas.nutrition import ScoreCriterionOut


class RecommendationOut(BaseModel):
    domain: str  # financial | nutritional
    priority: str  # alta | media | baixa
    title: str
    message: str
    impact_note: str | None = None


class CategoryTrendOut(BaseModel):
    category: str
    current_spent: float
    previous_spent: float
    change_pct: float | None


class RecurringProductOut(BaseModel):
    product_id: int
    product_name: str
    occurrences: int
    total_spent: float
    avg_unit_price: float


class FinancialScoreOut(BaseModel):
    score: int
    label: str
    has_sufficient_data: bool
    criteria: list[ScoreCriterionOut]


class SmartAnalysisResponse(BaseModel):
    month_ref: str
    generated_at: datetime
    ai_narrative_mode: str  # local_deterministico | llm_enriquecido
    has_sufficient_data: bool
    financial_score: FinancialScoreOut
    nutritional_score: int
    nutritional_label: str
    financial_summary: str
    nutritional_summary: str
    executive_summary: str
    key_issues: list[str]
    positive_points: list[str]
    improvement_suggestions: list[str]
    category_trends: list[CategoryTrendOut]
    recurring_products: list[RecurringProductOut]
    recommendations: list[RecommendationOut]
    nutritional_disclaimer: str


class SavedAnalysisHistoryOut(BaseModel):
    id: int
    month_ref: str
    financial_score: int
    nutritional_score: int
    financial_summary: str
    nutritional_summary: str
    created_at: datetime

    model_config = {"from_attributes": True}
