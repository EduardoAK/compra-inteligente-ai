from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db, normalize_database_url
from app.core.seed import seed_initial_data
from app.main import app


def _make_test_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_etapa3.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        seed_initial_data(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), test_engine


def test_database_tables_and_seed(tmp_path: Path) -> None:
    client, test_engine = _make_test_client(tmp_path)
    try:
        inspector = inspect(test_engine)
        table_names = set(inspector.get_table_names())
        expected = {
            "users",
            "establishments",
            "categories",
            "products",
            "product_corrections",
            "invoices",
            "invoice_items",
            "price_history",
            "budgets",
            "ai_analyses",
            "recommendations",
        }
        assert expected.issubset(table_names)

        resp = client.get("/api/v1/categories")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["financial"]) == 9
        assert len(data["nutritional"]) == 9
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def test_settings_read_and_update_persistence(tmp_path: Path) -> None:
    client, test_engine = _make_test_client(tmp_path)
    try:
        get_resp = client.get("/api/v1/settings")
        assert get_resp.status_code == 200
        initial = get_resp.json()
        assert initial["default_monthly_budget"] == 1800.0
        assert "ai_api_key" not in initial

        put_resp = client.put(
            "/api/v1/settings",
            json={
                "user_name": "Eduardo Teste",
                "default_monthly_budget": 2500.0,
                "alert_threshold_pct": 85.0,
            },
        )
        assert put_resp.status_code == 200
        updated = put_resp.json()
        assert updated["user_name"] == "Eduardo Teste"
        assert updated["default_monthly_budget"] == 2500.0
        assert updated["alert_threshold_pct"] == 85.0

        verify_resp = client.get("/api/v1/settings")
        assert verify_resp.json()["user_name"] == "Eduardo Teste"
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def test_normalize_database_url_for_cloud_postgres() -> None:
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("sqlite:///./local.db") == "sqlite:///./local.db"
