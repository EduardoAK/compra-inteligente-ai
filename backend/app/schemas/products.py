from datetime import datetime

from pydantic import BaseModel, Field, field_validator

VALID_FINANCIAL_CATEGORIES = {
    "Alimentação",
    "Bebidas",
    "Higiene pessoal",
    "Limpeza",
    "Hortifruti",
    "Carnes",
    "Laticínios",
    "Mercearia",
    "Outros",
}

VALID_NUTRITIONAL_CATEGORIES = {
    "Frutas",
    "Verduras e legumes",
    "Proteínas",
    "Carboidratos",
    "Laticínios",
    "Alimentos ultraprocessados",
    "Bebidas açucaradas",
    "Doces",
    "Outros",
}


class ProductOut(BaseModel):
    id: int
    normalized_name: str
    display_name: str
    financial_category: str
    nutritional_category: str
    classification_confidence: str
    classification_source: str
    user_corrected: bool
    last_unit_price: float | None
    updated_at: datetime
    occurrences: int = 0

    model_config = {"from_attributes": True}


class ProductClassificationUpdate(BaseModel):
    financial_category: str = Field(min_length=2, max_length=80)
    nutritional_category: str = Field(min_length=2, max_length=80)

    @field_validator("financial_category")
    @classmethod
    def check_financial_category(cls, value: str) -> str:
        if value not in VALID_FINANCIAL_CATEGORIES:
            raise ValueError(f"Categoria financeira inválida: {value}")
        return value

    @field_validator("nutritional_category")
    @classmethod
    def check_nutritional_category(cls, value: str) -> str:
        if value not in VALID_NUTRITIONAL_CATEGORIES:
            raise ValueError(f"Categoria nutricional inválida: {value}")
        return value


class ClassifyPreviewRequest(BaseModel):
    description: str = Field(min_length=2, max_length=255)


class ClassifyPreviewResponse(BaseModel):
    raw_description: str
    expanded_text: str
    tokens: list[str]
    financial_category: str
    nutritional_category: str
    classification_confidence: str
    classification_source: str
    explanation: str
