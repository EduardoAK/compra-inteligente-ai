from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_analytics.db"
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


def test_smart_report_generates_scores_recommendations_and_persists(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        brt = timezone(timedelta(hours=-3))
        now = datetime.now(brt)
        current_month = now.strftime("%Y-%m")
        prev_month = now.replace(day=15) - timedelta(days=30)

        # Mês anterior com arroz mais barato
        client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado Economico",
                "purchased_at": prev_month.isoformat(),
                "items": [
                    {"raw_description": "ARROZ BRANCO T1 5KG", "quantity": 1, "unit": "UN", "unit_price": 24.00},
                ],
            },
        )
        # Mês atual com arroz mais caro + ultraprocessados/refrigerante
        client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado Caro",
                "purchased_at": now.isoformat(),
                "items": [
                    {"raw_description": "ARROZ BRANCO T1 5KG", "quantity": 1, "unit": "UN", "unit_price": 32.00},
                    {"raw_description": "REFRIG COLA PET 2L", "quantity": 3, "unit": "UN", "unit_price": 10.00},
                    {"raw_description": "SALGADINHO CHIPS 140G", "quantity": 2, "unit": "UN", "unit_price": 9.00},
                ],
            },
        )

        resp = client.post(f"/api/v1/analytics/smart-report/save?month_ref={current_month}")
        assert resp.status_code == 200
        report = resp.json()

        assert report["has_sufficient_data"] is True
        assert 0 <= report["financial_score"]["score"] <= 100
        assert len(report["financial_score"]["criteria"]) == 4
        assert 0 <= report["nutritional_score"] <= 100
        assert len(report["recommendations"]) >= 2
        assert len(report["recurring_products"]) >= 1
        assert len(report["key_issues"]) >= 1
        assert "não constitui diagnóstico médico" in report["nutritional_disclaimer"].lower()

        hist = client.get("/api/v1/analytics/history")
        assert hist.status_code == 200
        assert len(hist.json()) == 1
        assert hist.json()[0]["month_ref"] == current_month
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
