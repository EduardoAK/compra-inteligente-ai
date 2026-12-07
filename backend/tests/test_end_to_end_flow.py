from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_e2e.db"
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


class _FakeHttpResponse:
    def __init__(self, status_code: int, text: str) -> None:
        self.status_code = status_code
        self.text = text


def test_sefaz_qrcode_real_http_mock_and_captcha_fallback(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        qr_url = (
            "https://www.sefaz.rs.gov.br/NFCE/NFCE-COM.aspx?"
            "p=43261200000000000191650010000009991000009999|2|1|1|XYZ"
        )
        sefaz_html = """
        <html><body>
          <div id="u20">SUPERMERCADO REAL SEFAZ</div>
          <div>CNPJ: 00.000.000/0001-91</div>
          <div>06/12/2026 10:15:00</div>
          <table id="tabResult">
            <tr>
              <td><span class="txtTit">TOMATE ITALIANO KG</span><span class="Rqtd">Qtde.:2,0</span><span class="RUN">UN: KG</span><span class="RvlUnit">Vl. Unit.: 8,00</span></td>
              <td><span class="valor">16,00</span></td>
            </tr>
            <tr>
              <td><span class="txtTit">FEIJAO CARIOCA 1KG</span><span class="Rqtd">Qtde.:2,0</span><span class="RUN">UN: UN</span><span class="RvlUnit">Vl. Unit.: 8,50</span></td>
              <td><span class="valor">17,00</span></td>
            </tr>
          </table>
        </body></html>
        """

        with patch("app.services.nfce_service.httpx.AsyncClient") as mock_client_cls:
            instance = mock_client_cls.return_value.__aenter__.return_value
            instance.get = AsyncMock(return_value=_FakeHttpResponse(200, sefaz_html))
            ok_resp = client.post("/api/v1/invoices/from-qrcode", json={"qr_content": qr_url})

        assert ok_resp.status_code == 200
        ok_data = ok_resp.json()
        assert ok_data["status"] == "success"
        assert ok_data["invoice"]["data_source"] == "SEFAZ_REAL"
        assert ok_data["invoice"]["total_amount"] == 33.0
        assert ok_data["invoice"]["items"][0]["nutritional_category"] == "Verduras e legumes"

        # Simula bloqueio Cloudflare/403 -> não deve inventar nada
        with patch("app.services.nfce_service.httpx.AsyncClient") as mock_client_cls:
            instance = mock_client_cls.return_value.__aenter__.return_value
            instance.get = AsyncMock(return_value=_FakeHttpResponse(403, "Access Denied Cloudflare"))
            blk_resp = client.post("/api/v1/invoices/from-qrcode", json={"qr_content": qr_url})

        assert blk_resp.status_code == 200
        blk_data = blk_resp.json()
        assert blk_data["status"] == "blocked_or_unavailable"
        assert blk_data["invoice"] is None
        assert len(blk_data["fallback_suggestions"]) >= 2
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def test_full_end_to_end_pipeline_charts_and_persistence(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        # Importa 3 cenários demo (inclui mês anterior + atual)
        assert client.post("/api/v1/invoices/demo", json={"scenario": "completa_mensal"}).status_code == 201
        assert client.post("/api/v1/invoices/demo", json={"scenario": "equilibrada"}).status_code == 201
        assert client.post("/api/v1/invoices/demo", json={"scenario": "ultraprocessados"}).status_code == 201

        fin = client.get("/api/v1/finance/summary").json()
        assert fin["invoice_count_total"] == 3
        assert len(fin["monthly_series"]) >= 2
        assert len(fin["category_breakdown"]) >= 4

        nut = client.get("/api/v1/nutrition/summary").json()
        assert nut["has_sufficient_data"] is True
        assert len(nut["group_breakdown"]) >= 4

        rep = client.post("/api/v1/analytics/smart-report/save").json()
        assert rep["has_sufficient_data"] is True
        assert len(rep["recommendations"]) >= 1
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
