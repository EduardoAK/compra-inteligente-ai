from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import InvoiceItem, Product, ProductCorrection
from app.schemas.products import (
    ClassifyPreviewRequest,
    ClassifyPreviewResponse,
    ProductClassificationUpdate,
    ProductOut,
)
from app.services.ai_classifier import analyze_product_description

router = APIRouter(prefix="/api/v1/products", tags=["Produtos e Categorização IA"])


@router.get("", response_model=list[ProductOut])
def list_products(
    q: str | None = Query(default=None, description="Busca por nome do produto"),
    financial_category: str | None = Query(default=None),
    nutritional_category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProductOut]:
    stmt = select(Product).order_by(Product.updated_at.desc(), Product.id.desc())
    if q:
        stmt = stmt.where(Product.display_name.ilike(f"%{q.strip()}%"))
    if financial_category:
        stmt = stmt.where(Product.financial_category == financial_category)
    if nutritional_category:
        stmt = stmt.where(Product.nutritional_category == nutritional_category)

    products = db.scalars(stmt).all()
    counts_rows = db.execute(
        select(InvoiceItem.product_id, func.count(InvoiceItem.id)).group_by(InvoiceItem.product_id)
    ).all()
    counts_map = {pid: count for pid, count in counts_rows}

    result: list[ProductOut] = []
    for prod in products:
        out = ProductOut.model_validate(prod)
        out.occurrences = counts_map.get(prod.id, 0)
        result.append(out)
    return result


@router.patch("/{product_id}/classification", response_model=ProductOut)
def update_product_classification(
    product_id: int,
    payload: ProductClassificationUpdate,
    db: Session = Depends(get_db),
) -> ProductOut:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produto não encontrado.")

    product.financial_category = payload.financial_category
    product.nutritional_category = payload.nutritional_category
    product.classification_confidence = "alta"
    product.classification_source = "manual"
    product.user_corrected = True

    # Atualiza itens históricos vinculados a este produto para manter consistência nos relatórios
    linked_items = db.scalars(select(InvoiceItem).where(InvoiceItem.product_id == product.id)).all()
    for item in linked_items:
        item.financial_category = payload.financial_category
        item.nutritional_category = payload.nutritional_category
        item.classification_confidence = "alta"

    # Salva na memória de aprendizado incremental para futuras notas
    correction = db.scalar(
        select(ProductCorrection).where(ProductCorrection.normalized_name == product.normalized_name)
    )
    if correction is None:
        db.add(
            ProductCorrection(
                normalized_name=product.normalized_name,
                financial_category=payload.financial_category,
                nutritional_category=payload.nutritional_category,
            )
        )
    else:
        correction.financial_category = payload.financial_category
        correction.nutritional_category = payload.nutritional_category

    db.commit()
    db.refresh(product)

    count = db.scalar(select(func.count(InvoiceItem.id)).where(InvoiceItem.product_id == product.id)) or 0
    out = ProductOut.model_validate(product)
    out.occurrences = count
    return out


@router.post("/classify-preview", response_model=ClassifyPreviewResponse)
def classify_preview(
    payload: ClassifyPreviewRequest,
    db: Session = Depends(get_db),
) -> ClassifyPreviewResponse:
    res = analyze_product_description(payload.description, db=db)
    return ClassifyPreviewResponse(
        raw_description=res.raw_description,
        expanded_text=res.expanded_text,
        tokens=res.tokens,
        financial_category=res.financial_category,
        nutritional_category=res.nutritional_category,
        classification_confidence=res.confidence,
        classification_source=res.source,
        explanation=res.explanation,
    )


@router.post("/reclassify-all")
def reclassify_unmodified_products(db: Session = Depends(get_db)) -> dict[str, int]:
    products = db.scalars(select(Product).where(Product.user_corrected.is_(False))).all()
    updated = 0
    for prod in products:
        res = analyze_product_description(prod.display_name, db=db)
        prod.financial_category = res.financial_category
        prod.nutritional_category = res.nutritional_category
        prod.classification_confidence = res.confidence
        prod.classification_source = res.source

        items = db.scalars(select(InvoiceItem).where(InvoiceItem.product_id == prod.id)).all()
        for item in items:
            item.financial_category = res.financial_category
            item.nutritional_category = res.nutritional_category
            item.classification_confidence = res.confidence
        updated += 1

    db.commit()
    return {"reclassified_products": updated}
