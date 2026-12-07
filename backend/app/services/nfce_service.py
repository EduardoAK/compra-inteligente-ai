from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
from defusedxml import ElementTree as DefusedET
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    Establishment,
    Invoice,
    InvoiceItem,
    PriceHistory,
    Product,
    ProductCorrection,
    User,
)
from app.schemas.invoices import InvoiceItemInput, ManualInvoiceCreate

UF_BY_IBGE_CODE: dict[str, str] = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}

SEFAZ_HOST_KEYWORDS = ("sefaz", "fazenda", "nfce", "sefa", "sefin", "sef", "set", "sat", "svrs", "portal")
MAX_XML_BYTES = 2 * 1024 * 1024  # 2 MB


@dataclass
class ParsedQRCode:
    raw_content: str
    url: str | None
    access_key: str | None
    cnpj_from_key: str | None
    state_uf: str | None
    is_official_sefaz_domain: bool


@dataclass
class ParsedInvoicePayload:
    establishment_name: str
    cnpj: str | None
    state_uf: str | None
    city: str | None
    purchased_at: datetime
    access_key: str | None
    qr_code_url: str | None
    total_amount: float
    data_source: str
    notes: str | None
    items: list[InvoiceItemInput]


def format_cnpj(raw: str | None) -> str | None:
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 14:
        return raw.strip()
    return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"


def normalize_product_name(raw_name: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw_name.strip().upper())
    return cleaned[:200]


def parse_sefaz_qrcode_url(raw_content: str) -> ParsedQRCode:
    """Extrai URL, chave de acesso (44 dígitos), UF e CNPJ de um QR Code NFC-e."""
    text = raw_content.strip()
    url: str | None = None
    is_official = False

    if text.lower().startswith(("http://", "https://")):
        parsed = urlparse(text)
        host = (parsed.hostname or "").lower()
        if parsed.scheme in ("http", "https") and host:
            url = text
            is_official = host.endswith(".gov.br") and any(k in host for k in SEFAZ_HOST_KEYWORDS)

    access_key: str | None = None
    if url:
        query = parse_qs(urlparse(url).query)
        for param_name in ("p", "chNFe", "chnfe", "chave"):
            if param_name in query and query[param_name]:
                candidate = query[param_name][0].split("|")[0]
                match = re.search(r"\d{44}", candidate)
                if match:
                    access_key = match.group(0)
                    break

    if access_key is None:
        match = re.search(r"\b\d{44}\b", text)
        if match:
            access_key = match.group(0)

    state_uf: str | None = None
    cnpj_from_key: str | None = None
    if access_key and len(access_key) == 44:
        state_uf = UF_BY_IBGE_CODE.get(access_key[:2])
        cnpj_from_key = format_cnpj(access_key[6:20])

    return ParsedQRCode(
        raw_content=text,
        url=url,
        access_key=access_key,
        cnpj_from_key=cnpj_from_key,
        state_uf=state_uf,
        is_official_sefaz_domain=is_official,
    )


def _parse_br_decimal(value: str) -> float:
    cleaned = re.sub(r"[^\d,.-]", "", value.strip())
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


def parse_sefaz_html(html: str, parsed_qr: ParsedQRCode) -> ParsedInvoicePayload | None:
    """Tenta extrair dados reais do HTML retornado por portais públicos da SEFAZ."""
    soup = BeautifulSoup(html, "lxml")

    # Detecta bloqueios explícitos / CAPTCHA / anti-bot
    lower_html = html.lower()
    blocked_markers = ("captcha", "recaptcha", "turnstile", "hcaptcha", "cloudflare", "não sou um robô")
    if any(marker in lower_html for marker in blocked_markers):
        return None

    # Layout padrão SVRS / RS / SP / PR / RJ (#tabResult com linhas contendo .txtTit, .Rqtd, .RvlUnit, .valor)
    rows = soup.select("#tabResult tr")
    items: list[InvoiceItemInput] = []

    for row in rows:
        name_el = row.select_one(".txtTit")
        if not name_el:
            continue
        raw_desc = re.sub(r"\s+", " ", name_el.get_text(" ", strip=True))
        qty_el = row.select_one(".Rqtd")
        unit_el = row.select_one(".RUN")
        unit_price_el = row.select_one(".RvlUnit")
        total_el = row.select_one(".valor")

        try:
            qty = _parse_br_decimal(qty_el.get_text().replace("Qtde.:", "")) if qty_el else 1.0
            unit = unit_el.get_text().replace("UN:", "").strip()[:10] if unit_el else "UN"
            unit_price = (
                _parse_br_decimal(unit_price_el.get_text().replace("Vl. Unit.:", ""))
                if unit_price_el
                else 0.0
            )
            total_price = _parse_br_decimal(total_el.get_text()) if total_el else round(qty * unit_price, 2)
            if unit_price <= 0 and total_price > 0 and qty > 0:
                unit_price = round(total_price / qty, 4)
            if raw_desc and qty > 0 and unit_price > 0 and total_price > 0:
                items.append(
                    InvoiceItemInput(
                        raw_description=raw_desc[:255],
                        quantity=qty,
                        unit=unit or "UN",
                        unit_price=unit_price,
                        total_price=total_price,
                    )
                )
        except ValueError:
            continue

    if not items:
        return None

    title_el = soup.select_one("#u20, .txtTopo")
    establishment_name = (
        re.sub(r"\s+", " ", title_el.get_text(" ", strip=True))
        if title_el
        else "Estabelecimento SEFAZ"
    )

    cnpj_match = re.search(r"CNPJ:\s*([\d./-]+)", soup.get_text(" "))
    cnpj = format_cnpj(cnpj_match.group(1)) if cnpj_match else parsed_qr.cnpj_from_key

    date_match = re.search(r"(\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2})", soup.get_text(" "))
    purchased_at = datetime.now(timezone.utc)
    if date_match:
        try:
            purchased_at = datetime.strptime(date_match.group(1), "%d/%m/%Y %H:%M:%S").replace(
                tzinfo=timezone(timedelta(hours=-3))
            )
        except ValueError:
            pass

    total_amount = round(sum(item.total_price or 0.0 for item in items), 2)

    return ParsedInvoicePayload(
        establishment_name=establishment_name[:200],
        cnpj=cnpj,
        state_uf=parsed_qr.state_uf,
        city=None,
        purchased_at=purchased_at,
        access_key=parsed_qr.access_key,
        qr_code_url=parsed_qr.url,
        total_amount=total_amount,
        data_source="SEFAZ_REAL",
        notes="Dados obtidos diretamente da consulta pública da SEFAZ.",
        items=items,
    )


async def consult_sefaz_qrcode(qr_content: str) -> tuple[str, str, ParsedQRCode, ParsedInvoicePayload | None]:
    """Consulta a URL do QR Code na SEFAZ com segurança e sem inventar dados em falhas."""
    parsed = parse_sefaz_qrcode_url(qr_content)
    if not parsed.url:
        if parsed.access_key:
            return (
                "unsupported_portal_layout",
                "Chave de acesso de 44 dígitos identificada, porém sem URL completa da SEFAZ. "
                "Importe o XML da nota ou cadastre os itens manualmente.",
                parsed,
                None,
            )
        return (
            "invalid_qr",
            "O conteúdo lido não corresponde a uma URL de QR Code NFC-e nem a uma chave de 44 dígitos válida.",
            parsed,
            None,
        )

    if not parsed.is_official_sefaz_domain:
        return (
            "invalid_qr",
            "Por segurança, apenas domínios oficiais da SEFAZ (.gov.br) são consultados automaticamente.",
            parsed,
            None,
        )

    headers = {
        "User-Agent": "CompraInteligenteAI/1.0 (+consulta-publica-nfce)",
        "Accept": "text/html,application/xhtml+xml",
    }

    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            response = await client.get(parsed.url, headers=headers)
    except httpx.HTTPError as exc:
        return (
            "blocked_or_unavailable",
            f"Não foi possível conectar ao portal da SEFAZ ({exc.__class__.__name__}). "
            "Nenhum dado foi inventado; use importação de XML, entrada manual ou nota de demonstração.",
            parsed,
            None,
        )

    if response.status_code in (403, 429, 503):
        return (
            "blocked_or_unavailable",
            f"O portal estadual da SEFAZ retornou HTTP {response.status_code} (proteção contra automação/indisponibilidade). "
            "Nenhum dado foi inventado; importe o XML autorizado ou registre os produtos manualmente.",
            parsed,
            None,
        )

    if response.status_code >= 400:
        return (
            "blocked_or_unavailable",
            f"O portal da SEFAZ respondeu com erro HTTP {response.status_code}.",
            parsed,
            None,
        )

    lower_body = response.text.lower()
    if any(m in lower_body for m in ("captcha", "turnstile", "recaptcha", "hcaptcha", "cloudflare")):
        return (
            "blocked_or_unavailable",
            "O portal da SEFAZ exige verificação anti-bot/CAPTCHA para consulta automatizada. "
            "Respeitando as regras do serviço, nenhum dado foi contornado ou inventado. "
            "Utilize o upload de XML da nota ou a entrada manual.",
            parsed,
            None,
        )

    payload = parse_sefaz_html(response.text, parsed)
    if payload is None:
        return (
            "unsupported_portal_layout",
            "Portal estadual acessado, mas o layout HTML não retornou itens legíveis automaticamente. "
            "Utilize o upload do XML oficial da NFC-e ou informe os itens manualmente.",
            parsed,
            None,
        )

    return ("success", "Nota fiscal consultada com sucesso na SEFAZ.", parsed, payload)


def _find_text(element: Any, local_name: str) -> str | None:
    for child in element.iter():
        tag = child.tag.split("}")[-1]
        if tag == local_name and child.text:
            return child.text.strip()
    return None


def parse_nfce_xml(xml_bytes: bytes) -> ParsedInvoicePayload:
    """Faz parse seguro (defusedxml) de um XML autorizado de NFC-e/NF-e."""
    if not xml_bytes or len(xml_bytes) > MAX_XML_BYTES:
        raise ValueError("Arquivo XML vazio ou acima do limite permitido (2 MB).")

    try:
        root = DefusedET.fromstring(xml_bytes)
    except Exception as exc:
        raise ValueError(f"XML inválido ou malformado: {exc}") from exc

    inf_nfe = None
    for elem in root.iter():
        if elem.tag.split("}")[-1] == "infNFe":
            inf_nfe = elem
            break

    if inf_nfe is None:
        raise ValueError("Estrutura <infNFe> não encontrada. Envie um XML válido de NF-e ou NFC-e.")

    access_key_raw = inf_nfe.attrib.get("Id", "")
    access_key = re.sub(r"^NFe", "", access_key_raw).strip() or None

    emit_el = next((el for el in inf_nfe if el.tag.split("}")[-1] == "emit"), None)
    ide_el = next((el for el in inf_nfe if el.tag.split("}")[-1] == "ide"), None)
    total_el = next((el for el in inf_nfe if el.tag.split("}")[-1] == "total"), None)

    establishment_name = (
        _find_text(emit_el, "xNome") or _find_text(emit_el, "xFant")
        if emit_el is not None
        else None
    ) or "Estabelecimento XML"
    cnpj = format_cnpj(_find_text(emit_el, "CNPJ")) if emit_el is not None else None
    state_uf = _find_text(emit_el, "UF") if emit_el is not None else None
    city = _find_text(emit_el, "xMun") if emit_el is not None else None

    dh_emi = (_find_text(ide_el, "dhEmi") or _find_text(ide_el, "dEmi")) if ide_el is not None else None
    purchased_at = datetime.now(timezone.utc)
    if dh_emi:
        try:
            purchased_at = datetime.fromisoformat(dh_emi)
        except ValueError:
            pass

    items: list[InvoiceItemInput] = []
    for det in inf_nfe:
        if det.tag.split("}")[-1] != "det":
            continue
        prod_el = next((el for el in det if el.tag.split("}")[-1] == "prod"), None)
        if prod_el is None:
            continue
        x_prod = _find_text(prod_el, "xProd")
        q_com = _find_text(prod_el, "qCom") or "1"
        u_com = _find_text(prod_el, "uCom") or "UN"
        v_un = _find_text(prod_el, "vUnCom")
        v_prod = _find_text(prod_el, "vProd")
        if not x_prod:
            continue

        qty = float(q_com)
        total_price = float(v_prod) if v_prod else round(qty * float(v_un or 0), 2)
        unit_price = float(v_un) if v_un else round(total_price / qty, 4)
        if qty > 0 and unit_price > 0 and total_price > 0:
            items.append(
                InvoiceItemInput(
                    raw_description=x_prod[:255],
                    quantity=qty,
                    unit=u_com[:20],
                    unit_price=unit_price,
                    total_price=round(total_price, 2),
                )
            )

    if not items:
        raise ValueError("Nenhum produto válido encontrado nas tags <det>/<prod> do XML.")

    v_nf = _find_text(total_el, "vNF") if total_el is not None else None
    total_amount = round(float(v_nf), 2) if v_nf else round(sum(i.total_price or 0.0 for i in items), 2)

    return ParsedInvoicePayload(
        establishment_name=establishment_name[:200],
        cnpj=cnpj,
        state_uf=state_uf[:4] if state_uf else None,
        city=city[:100] if city else None,
        purchased_at=purchased_at,
        access_key=access_key,
        qr_code_url=None,
        total_amount=total_amount,
        data_source="XML_IMPORTADO",
        notes="Importado a partir de arquivo XML oficial de NFC-e/NF-e.",
        items=items,
    )


def build_demo_invoice_payload(scenario: str) -> ParsedInvoicePayload:
    """Gera notas fiscais de demonstração sem dados pessoais reais."""
    now = datetime.now(timezone(timedelta(hours=-3)))

    if scenario == "ultraprocessados":
        items = [
            InvoiceItemInput(raw_description="REFRIG GUARANA 2L", quantity=2, unit="UN", unit_price=8.90),
            InvoiceItemInput(raw_description="SALGADINHO MILHO CHIPS 140G", quantity=3, unit="UN", unit_price=9.50),
            InvoiceItemInput(raw_description="BISC RECH CHOCOLATE 130G", quantity=4, unit="UN", unit_price=3.99),
            InvoiceItemInput(raw_description="LASANHA CONG BOLONHESA 600G", quantity=2, unit="UN", unit_price=16.50),
            InvoiceItemInput(raw_description="SALSICHA HOT DOG PCT 500G", quantity=2, unit="UN", unit_price=11.20),
            InvoiceItemInput(raw_description="SUCO NECTAR UVA CX 1L", quantity=2, unit="UN", unit_price=7.40),
        ]
        return ParsedInvoicePayload(
            establishment_name="MERCADO DEMO EXPRESS LTDA",
            cnpj="00.000.000/0002-72",
            state_uf="RS",
            city="PORTO ALEGRE",
            purchased_at=now - timedelta(days=3),
            access_key=None,
            qr_code_url=None,
            total_amount=round(sum(i.total_price or 0.0 for i in items), 2),
            data_source="DEMO_SIMULADA",
            notes="Nota simulada de demonstração (cenário com excesso de ultraprocessados e bebidas açucaradas).",
            items=items,
        )

    if scenario == "completa_mensal":
        items = [
            InvoiceItemInput(raw_description="ARROZ BRANCO T1 5KG", quantity=1, unit="UN", unit_price=27.40),
            InvoiceItemInput(raw_description="FEIJAO CARIOCA 1KG", quantity=2, unit="UN", unit_price=8.20),
            InvoiceItemInput(raw_description="PATINHO BOVINO MOIDO KG", quantity=1.5, unit="KG", unit_price=39.90),
            InvoiceItemInput(raw_description="LEITE INTEGRAL UHT 1L", quantity=6, unit="UN", unit_price=4.89),
            InvoiceItemInput(raw_description="TOMATE ITALIANO KG", quantity=1.2, unit="KG", unit_price=8.50),
            InvoiceItemInput(raw_description="MACA GALA KG", quantity=1.5, unit="KG", unit_price=9.90),
            InvoiceItemInput(raw_description="ALFACE CRESPA UN", quantity=2, unit="UN", unit_price=3.50),
            InvoiceItemInput(raw_description="SABAO PO 1.6KG", quantity=1, unit="UN", unit_price=21.90),
            InvoiceItemInput(raw_description="CREME DENTAL 90G", quantity=2, unit="UN", unit_price=5.40),
        ]
        return ParsedInvoicePayload(
            establishment_name="SUPERMERCADO MODELO SUL LTDA",
            cnpj="00.000.000/0001-91",
            state_uf="RS",
            city="CARLOS BARBOSA",
            purchased_at=now - timedelta(days=32),
            access_key=None,
            qr_code_url=None,
            total_amount=round(sum(i.total_price or 0.0 for i in items), 2),
            data_source="DEMO_SIMULADA",
            notes="Nota simulada do mês anterior para comparação histórica e de preços.",
            items=items,
        )

    # Padrão: equilibrada
    items = [
        InvoiceItemInput(raw_description="BANANA PRATA KG", quantity=1.4, unit="KG", unit_price=6.90),
        InvoiceItemInput(raw_description="BROCOLIS NINJA UN", quantity=2, unit="UN", unit_price=5.50),
        InvoiceItemInput(raw_description="PEITO FRANGO RESF KG", quantity=1.3, unit="KG", unit_price=21.50),
        InvoiceItemInput(raw_description="OVOS BRANCOS C/12", quantity=2, unit="UN", unit_price=11.90),
        InvoiceItemInput(raw_description="ARROZ BRANCO T1 5KG", quantity=1, unit="UN", unit_price=29.90),
        InvoiceItemInput(raw_description="IOGURTE NATURAL 170G", quantity=4, unit="UN", unit_price=3.80),
        InvoiceItemInput(raw_description="DET LIQ NEUTRO 500ML", quantity=2, unit="UN", unit_price=2.75),
    ]
    return ParsedInvoicePayload(
        establishment_name="SUPERMERCADO MODELO SUL LTDA",
        cnpj="00.000.000/0001-91",
        state_uf="RS",
        city="CARLOS BARBOSA",
        purchased_at=now - timedelta(days=1),
        access_key=None,
        qr_code_url=None,
        total_amount=round(sum(i.total_price or 0.0 for i in items), 2),
        data_source="DEMO_SIMULADA",
        notes="Nota simulada de demonstração (compra equilibrada).",
        items=items,
    )


def _get_or_create_establishment(
    db: Session,
    name: str,
    cnpj: str | None,
    state_uf: str | None,
    city: str | None,
) -> Establishment:
    formatted_cnpj = format_cnpj(cnpj)
    est = None
    if formatted_cnpj:
        est = db.scalar(select(Establishment).where(Establishment.cnpj == formatted_cnpj))
    if est is None:
        est = db.scalar(select(Establishment).where(Establishment.name == name.strip()))
    if est is None:
        est = Establishment(
            cnpj=formatted_cnpj,
            name=name.strip()[:200],
            state_uf=state_uf.upper()[:4] if state_uf else None,
            city=city.strip()[:100] if city else None,
        )
        db.add(est)
        db.flush()
    return est


def _default_item_classification(db: Session, normalized_name: str) -> tuple[str, str, str, str]:
    correction = db.scalar(
        select(ProductCorrection).where(ProductCorrection.normalized_name == normalized_name)
    )
    if correction is not None:
        return (correction.financial_category, correction.nutritional_category, "alta", "manual")
    return ("Outros", "Outros", "desconhecida", "ia_regras")


def save_invoice_payload(db: Session, user: User, payload: ParsedInvoicePayload) -> Invoice:
    """Persiste estabelecimento, produtos, nota fiscal, itens e histórico de preços."""
    est = _get_or_create_establishment(
        db,
        name=payload.establishment_name,
        cnpj=payload.cnpj,
        state_uf=payload.state_uf,
        city=payload.city,
    )

    invoice = Invoice(
        user_id=user.id,
        establishment_id=est.id,
        access_key=payload.access_key,
        qr_code_url=payload.qr_code_url,
        purchased_at=payload.purchased_at,
        total_amount=round(payload.total_amount, 2),
        items_count=len(payload.items),
        data_source=payload.data_source,
        notes=payload.notes,
    )
    db.add(invoice)
    db.flush()

    for item in payload.items:
        norm = normalize_product_name(item.raw_description)
        product = db.scalar(select(Product).where(Product.normalized_name == norm))

        # Hook preparado para o motor de PLN completo (Etapa 5)
        try:
            from app.services.ai_classifier import classify_product_text

            fin_cat, nut_cat, confidence, source = classify_product_text(item.raw_description, db)
        except ImportError:
            fin_cat, nut_cat, confidence, source = _default_item_classification(db, norm)

        if product is None:
            product = Product(
                normalized_name=norm,
                display_name=item.raw_description.strip()[:200],
                financial_category=fin_cat,
                nutritional_category=nut_cat,
                classification_confidence=confidence,
                classification_source=source,
                user_corrected=(source == "manual"),
                last_unit_price=round(item.unit_price, 4),
            )
            db.add(product)
            db.flush()
        else:
            product.last_unit_price = round(item.unit_price, 4)

        inv_item = InvoiceItem(
            invoice_id=invoice.id,
            product_id=product.id,
            raw_description=item.raw_description.strip()[:255],
            quantity=item.quantity,
            unit=item.unit.strip()[:20],
            unit_price=round(item.unit_price, 4),
            total_price=round(item.total_price or (item.quantity * item.unit_price), 2),
            financial_category=product.financial_category,
            nutritional_category=product.nutritional_category,
            classification_confidence=product.classification_confidence,
        )
        db.add(inv_item)

        db.add(
            PriceHistory(
                product_id=product.id,
                establishment_id=est.id,
                invoice_id=invoice.id,
                unit_price=round(item.unit_price, 4),
                recorded_at=payload.purchased_at,
            )
        )

    db.commit()
    db.refresh(invoice)
    return invoice


def build_manual_payload(body: ManualInvoiceCreate) -> ParsedInvoicePayload:
    total = round(sum(i.total_price or (i.quantity * i.unit_price) for i in body.items), 2)
    return ParsedInvoicePayload(
        establishment_name=body.establishment_name,
        cnpj=format_cnpj(body.cnpj),
        state_uf=body.state_uf,
        city=body.city,
        purchased_at=body.purchased_at or datetime.now(timezone.utc),
        access_key=body.access_key,
        qr_code_url=body.qr_code_url,
        total_amount=total,
        data_source="MANUAL",
        notes=body.notes or "Nota registrada manualmente pelo usuário.",
        items=body.items,
    )
