from pydantic import BaseModel, Field


class CategoryOut(BaseModel):
    id: int
    name: str
    kind: str
    slug: str
    description: str
    color_hex: str

    model_config = {"from_attributes": True}


class CategoriesResponse(BaseModel):
    financial: list[CategoryOut]
    nutritional: list[CategoryOut]


class UserSettingsOut(BaseModel):
    user_name: str
    default_monthly_budget: float
    alert_threshold_pct: float
    ai_provider: str
    ai_configured: bool
    database_backend: str


class UserSettingsUpdate(BaseModel):
    user_name: str = Field(min_length=2, max_length=120)
    default_monthly_budget: float = Field(gt=0, le=1_000_000)
    alert_threshold_pct: float = Field(ge=10, le=100)
