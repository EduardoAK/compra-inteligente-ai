from pydantic import BaseModel


class NutritionGroupBreakdownOut(BaseModel):
    category: str
    items_count: int
    total_spent: float
    percentage_of_food: float
    color_hex: str


class ScoreCriterionOut(BaseModel):
    name: str
    points: float
    max_points: float
    description: str


class FoodSubstitutionOut(BaseModel):
    purchased_item: str
    nutritional_category: str
    suggested_swap: str
    reason: str


class NutritionSummaryResponse(BaseModel):
    month_ref: str
    has_sufficient_data: bool
    quality_score: int
    quality_label: str
    food_items_analyzed: int
    non_food_items_excluded: int
    unknown_items_count: int
    fresh_produce_variety_count: int
    protein_items_count: int
    ultraprocessed_share_pct: float
    sugary_drinks_and_sweets_share_pct: float
    fresh_and_protein_share_pct: float
    group_breakdown: list[NutritionGroupBreakdownOut]
    score_criteria: list[ScoreCriterionOut]
    highlights: list[str]
    alerts: list[str]
    substitutions: list[FoodSubstitutionOut]
    disclaimer: str
