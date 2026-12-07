from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_finance.db"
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


def test_finance_totals_budget_alerts_and_price_comparison(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        brt = timezone(timedelta(hours=-3))
        now = datetime.now(brt)
        current_month = now.strftime("%Y-%m")
        prev_month_dt = now.replace(day=15) - timedelta(days=30)

        # Compra 1: mês anterior
        r1 = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado A",
                "purchased_at": prev_month_dt.isoformat(),
                "items": [
                    {"raw_description": "ARROZ BRANCO T1 5KG", "quantity": 1, "unit": "UN", "unit_price": 25.00},
                    {"raw_description": "LEITE INTEGRAL 1L", "quantity": 4, "unit": "UN", "unit_price": 5.00},
                ],
            },
        )
        assert r1.status_code == 201  # Total = 45.00

        # Compra 2: hoje no mês atual
        r2 = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado B",
                "purchased_at": now.isoformat(),
                "items": [
                    {"raw_description": "ARROZ BRANCO T1 5KG", "quantity": 1, "unit": "UN", "unit_price": 30.00},
                    {"raw_description": "PEITO FRANGO RESF KG", "quantity": 2, "unit": "KG", "unit_price": 25.00},
                ],
            },
        )
        assert r2.status_code == 201  # Total = 80.00

        # Compra 3: hoje no mês atual no Mercado A
        r3 = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado A",
                "purchased_at": now.isoformat(),
                "items": [
                    {"raw_description": "BANANA PRATA KG", "quantity": 2, "unit": "KG", "unit_price": 6.00},
                ],
            },
        )
        assert r3.status_code == 201  # Total = 12.00

        # Define orçamento de R$ 100,00 com alerta em 80% -> gasto mês atual = 92.00 (92% -> status 'alerta')
        b_resp = client.put(
            "/api/v1/finance/budget",
            json={"month_ref": current_month, "limit_amount": 100.0, "alert_threshold_pct": 80.0},
        )
        assert b_resp.status_code == 200
        assert b_resp.json()["status"] == "alerta"
        assert b_resp.json()["spent_amount"] == 92.0

        summary = client.get(f"/api/v1/finance/summary?month_ref={current_month}").json()
        assert summary["month_total"] == 92.0
        assert summary["day_total"] == 92.0
        assert summary["previous_month_total"] == 45.0
        assert summary["invoice_count_month"] == 2
        assert summary["average_ticket"] == 46.0
        assert summary["month_change_pct"] == 104.4
        assert len(summary["category_breakdown"]) >= 2
        assert summary["top_establishments"][0]["name"] == "Mercado B"

        # Comparação de preços do arroz: 25.00 vs 30.00 (+20%)
        arroz_cmp = [p for p in summary["price_comparisons"] if "ARROZ" in p["product_name"]]
        assert len(arroz_cmp) == 1
        assert arroz_cmp[0]["min_price"] == 25.0
        assert arroz_cmp[0]["max_price"] == 30.0
        assert arroz_cmp[0]["variation_pct"] == 20.0
        assert arroz_cmp[0]["cheapest_establishment"] == "Mercado A"

        # Reduz orçamento para R$ 80 -> deve ficar 'excedido'
        b_over = client.put(
            "/api/v1/finance/budget",
            json={"month_ref": current_month, "limit_amount": 80.0, "alert_threshold_pct": 80.0},
        ).json()
        assert b_over["status"] == "excedido"
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
