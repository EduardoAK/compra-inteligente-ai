from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.entities import Invoice
from app.routers.system import _get_or_seed_user
from app.schemas.invoices import (
    DemoInvoiceRequest,
    InvoiceOut,
    ManualInvoiceCreate,
    QRCodeInspectRequest,
    QRCodeLookupResponse,
    QRCodeMetadataOut,
)
from app.services.nfce_service import (
    build_demo_invoice_payload,
    build_manual_payload,
    consult_sefaz_qrcode,
    parse_nfce_xml,
    save_invoice_payload,
)

router = APIRouter(prefix="/api/v1/invoices", tags=["Notas Fiscais e QR Code"])

FALLBACK_TIPS = [
    "Baixe ou exporte o XML da NFC-e no portal estadual e faça o upload aqui.",
    "Cadastre os produtos manualmente com valor unitário e quantidade.",
    "Utilize uma nota fiscal de demonstração para testar os recursos do sistema.",
]


@router.get("", response_model=list[InvoiceOut])
def list_invoices(db: Session = Depends(get_db)) -> list[InvoiceOut]:
    invoices = db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .order_by(Invoice.purchased_at.desc(), Invoice.id.desc())
    ).unique().all()
    return [InvoiceOut.model_validate(inv) for inv in invoices]


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)) -> InvoiceOut:
    invoice = db.scalar(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .where(Invoice.id == invoice_id)
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota fiscal não encontrada.")
    return InvoiceOut.model_validate(invoice)


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(invoice_id: int, db: Session = Depends(get_db)) -> None:
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota fiscal não encontrada.")
    db.delete(invoice)
    db.commit()


@router.post("/from-qrcode", response_model=QRCodeLookupResponse)
async def import_from_qrcode(
    body: QRCodeInspectRequest,
    db: Session = Depends(get_db),
) -> QRCodeLookupResponse:
    user = _get_or_seed_user(db)
    lookup_status, message, parsed_qr, payload = await consult_sefaz_qrcode(body.qr_content)

    metadata = QRCodeMetadataOut(
        raw_content=parsed_qr.raw_content,
        url=parsed_qr.url,
        access_key=parsed_qr.access_key,
        cnpj_from_key=parsed_qr.cnpj_from_key,
        state_uf=parsed_qr.state_uf,
        is_official_sefaz_domain=parsed_qr.is_official_sefaz_domain,
    )

    saved_invoice: InvoiceOut | None = None
    if lookup_status == "success" and payload is not None and body.save_if_success:
        saved = save_invoice_payload(db, user, payload)
        saved = db.scalar(
            select(Invoice)
            .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
            .where(Invoice.id == saved.id)
        )
        saved_invoice = InvoiceOut.model_validate(saved)

    return QRCodeLookupResponse(
        status=lookup_status,  # type: ignore[arg-type]
        message=message,
        metadata=metadata,
        invoice=saved_invoice,
        fallback_suggestions=[] if lookup_status == "success" else FALLBACK_TIPS,
    )


@router.post("/from-xml", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
async def import_from_xml(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xml"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Envie um arquivo com extensão .xml.",
        )

    raw_bytes = await file.read()
    try:
        payload = parse_nfce_xml(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    user = _get_or_seed_user(db)
    saved = save_invoice_payload(db, user, payload)
    loaded = db.scalar(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .where(Invoice.id == saved.id)
    )
    return InvoiceOut.model_validate(loaded)


@router.post("/manual", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_manual_invoice(
    body: ManualInvoiceCreate,
    db: Session = Depends(get_db),
) -> InvoiceOut:
    user = _get_or_seed_user(db)
    payload = build_manual_payload(body)
    saved = save_invoice_payload(db, user, payload)
    loaded = db.scalar(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .where(Invoice.id == saved.id)
    )
    return InvoiceOut.model_validate(loaded)


@router.post("/demo", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_demo_invoice(
    body: DemoInvoiceRequest | None = None,
    db: Session = Depends(get_db),
) -> InvoiceOut:
    user = _get_or_seed_user(db)
    scenario = body.scenario if body else "equilibrada"
    payload = build_demo_invoice_payload(scenario)
    saved = save_invoice_payload(db, user, payload)
    loaded = db.scalar(
        select(Invoice)
        .options(joinedload(Invoice.establishment), joinedload(Invoice.items))
        .where(Invoice.id == saved.id)
    )
    return InvoiceOut.model_validate(loaded)
