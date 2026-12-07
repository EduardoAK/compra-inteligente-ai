from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

DataSourceType = Literal["SEFAZ_REAL", "XML_IMPORTADO", "MANUAL", "DEMO_SIMULADA"]


class InvoiceItemInput(BaseModel):
    raw_description: str = Field(min_length=2, max_length=255)
    quantity: float = Field(gt=0, le=10000)
    unit: str = Field(default="UN", min_length=1, max_length=20)
    unit_price: float = Field(gt=0, le=100000)
    total_price: float | None = Field(default=None, gt=0, le=1000000)

    @model_validator(mode="after")
    def compute_total_if_missing(self) -> "InvoiceItemInput":
        if self.total_price is None:
            self.total_price = round(self.quantity * self.unit_price, 2)
        return self


class ManualInvoiceCreate(BaseModel):
    establishment_name: str = Field(min_length=2, max_length=200)
    cnpj: str | None = Field(default=None, max_length=20)
    state_uf: str | None = Field(default=None, max_length=4)
    city: str | None = Field(default=None, max_length=100)
    purchased_at: datetime | None = None
    access_key: str | None = Field(default=None, max_length=60)
    qr_code_url: str | None = None
    notes: str | None = Field(default=None, max_length=500)
    items: list[InvoiceItemInput] = Field(min_length=1, max_length=300)


class QRCodeInspectRequest(BaseModel):
    qr_content: str = Field(min_length=10, max_length=2000)
    save_if_success: bool = True


class DemoInvoiceRequest(BaseModel):
    scenario: Literal["equilibrada", "ultraprocessados", "completa_mensal"] = "equilibrada"


class EstablishmentOut(BaseModel):
    id: int
    cnpj: str | None
    name: str
    state_uf: str | None
    city: str | None

    model_config = {"from_attributes": True}


class InvoiceItemOut(BaseModel):
    id: int
    product_id: int
    raw_description: str
    quantity: float
    unit: str
    unit_price: float
    total_price: float
    financial_category: str
    nutritional_category: str
    classification_confidence: str

    model_config = {"from_attributes": True}


class InvoiceOut(BaseModel):
    id: int
    access_key: str | None
    qr_code_url: str | None
    purchased_at: datetime
    total_amount: float
    items_count: int
    data_source: str
    notes: str | None
    created_at: datetime
    establishment: EstablishmentOut
    items: list[InvoiceItemOut] = []

    model_config = {"from_attributes": True}


class QRCodeMetadataOut(BaseModel):
    raw_content: str
    url: str | None
    access_key: str | None
    cnpj_from_key: str | None
    state_uf: str | None
    is_official_sefaz_domain: bool


class QRCodeLookupResponse(BaseModel):
    status: Literal["success", "blocked_or_unavailable", "unsupported_portal_layout", "invalid_qr"]
    message: str
    metadata: QRCodeMetadataOut
    invoice: InvoiceOut | None = None
    fallback_suggestions: list[str] = []
