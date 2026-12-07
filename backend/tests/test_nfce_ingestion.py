from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app
from app.services.nfce_service import parse_sefaz_html, parse_sefaz_qrcode_url


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_nfce.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    with TestingSession() as db:
        seed_initial_data(db)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), test_engine


def test_parse_sefaz_qrcode_url_valid_and_ssrf_block() -> None:
    valid_url = (
        "https://www.sefaz.rs.gov.br/NFCE/NFCE-COM.aspx?"
        "p=43261200000000000191650010000001231000001234|2|1|1|ABCDEF"
    )
    parsed = parse_sefaz_qrcode_url(valid_url)
    assert parsed.is_official_sefaz_domain is True
    assert parsed.access_key == "43261200000000000191650010000001231000001234"
    assert parsed.state_uf == "RS"
    assert parsed.cnpj_from_key == "00.000.000/0001-91"

    unsafe = parse_sefaz_qrcode_url("http://127.0.0.1:8000/internal?p=43261200000000000191650010000001231000001234")
    assert unsafe.is_official_sefaz_domain is False


def test_parse_sefaz_html_extracts_real_items_and_rejects_captcha() -> None:
    parsed_qr = parse_sefaz_qrcode_url(
        "https://www.sefaz.rs.gov.br/NFCE/NFCE-COM.aspx?p=43261200000000000191650010000001231000001234|2|1|1|ABC"
    )
    sample_html = """
    <html><body>
      <div id="u20">SUPERMERCADO MODELO SUL LTDA</div>
      <div>CNPJ: 00.000.000/0001-91</div>
      <div>Emissão: 05/12/2026 14:30:00</div>
      <table id="tabResult">
        <tr>
          <td><span class="txtTit">BANANA PRATA KG</span><span class="Rqtd">Qtde.:1,5</span><span class="RUN">UN: KG</span><span class="RvlUnit">Vl. Unit.: 6,00</span></td>
          <td><span class="valor">9,00</span></td>
        </tr>
      </table>
    </body></html>
    """
    payload = parse_sefaz_html(sample_html, parsed_qr)
    assert payload is not None
    assert payload.data_source == "SEFAZ_REAL"
    assert payload.total_amount == 9.0
    assert len(payload.items) == 1
    assert payload.items[0].raw_description == "BANANA PRATA KG"

    captcha_html = "<html><body><div>Confirme no reCAPTCHA que você não é um robô</div></body></html>"
    assert parse_sefaz_html(captcha_html, parsed_qr) is None


def test_qrcode_endpoint_rejects_non_official_url(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        resp = client.post(
            "/api/v1/invoices/from-qrcode",
            json={"qr_content": "https://site-qualquer.com/nota?id=123"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "invalid_qr"
        assert data["invoice"] is None
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def test_xml_upload_manual_and_demo_invoices(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        xml_path = Path(__file__).resolve().parents[1] / "app" / "data" / "demo_nfce.xml"
        with xml_path.open("rb") as f:
            xml_resp = client.post(
                "/api/v1/invoices/from-xml",
                files={"file": ("demo_nfce.xml", f, "application/xml")},
            )
        assert xml_resp.status_code == 201
        xml_data = xml_resp.json()
        assert xml_data["data_source"] == "XML_IMPORTADO"
        assert xml_data["total_amount"] == 89.21
        assert xml_data["items_count"] == 5

        bad_ext = client.post(
            "/api/v1/invoices/from-xml",
            files={"file": ("nota.txt", b"conteudo qualquer", "text/plain")},
        )
        assert bad_ext.status_code == 400

        manual_resp = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado Bairro Teste",
                "items": [
                    {"raw_description": "LEITE INTEGRAL 1L", "quantity": 2, "unit": "UN", "unit_price": 5.50}
                ],
            },
        )
        assert manual_resp.status_code == 201
        assert manual_resp.json()["data_source"] == "MANUAL"
        assert manual_resp.json()["total_amount"] == 11.0

        demo_resp = client.post("/api/v1/invoices/demo", json={"scenario": "equilibrada"})
        assert demo_resp.status_code == 201
        assert demo_resp.json()["data_source"] == "DEMO_SIMULADA"

        list_resp = client.get("/api/v1/invoices")
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 3
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
