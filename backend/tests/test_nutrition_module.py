from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "test_nutrition.db"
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


def test_nutrition_empty_state_and_disclaimer(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        resp = client.get("/api/v1/nutrition/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_sufficient_data"] is False
        assert data["quality_score"] == 0
        assert "não constitui diagnóstico médico" in data["disclaimer"].lower()
    finally:
        app.dependency_overrides.clear()
        eng.dispose()


def test_nutrition_balanced_vs_ultraprocessed_scoring(tmp_path: Path) -> None:
    # 1. Cenário equilibrado
    client1, eng1 = _setup_client(tmp_path / "c1")
    try:
        (tmp_path / "c1").mkdir(exist_ok=True)
        r = client1.post("/api/v1/invoices/demo", json={"scenario": "equilibrada"})
        assert r.status_code == 201
        nut_bal = client1.get("/api/v1/nutrition/summary").json()
        assert nut_bal["has_sufficient_data"] is True
        assert nut_bal["non_food_items_excluded"] == 1  # DET LIQ NEUTRO 500ML
        assert nut_bal["protein_items_count"] >= 2
        assert nut_bal["quality_score"] >= 70
        assert len(nut_bal["score_criteria"]) == 4
    finally:
        app.dependency_overrides.clear()
        eng1.dispose()

    # 2. Cenário com excesso de ultraprocessados
    (tmp_path / "c2").mkdir(exist_ok=True)
    client2, eng2 = _setup_client(tmp_path / "c2")
    try:
        r = client2.post("/api/v1/invoices/demo", json={"scenario": "ultraprocessados"})
        assert r.status_code == 201
        nut_ultra = client2.get("/api/v1/nutrition/summary").json()
        assert nut_ultra["has_sufficient_data"] is True
        assert nut_ultra["ultraprocessed_share_pct"] >= 40.0
        assert nut_ultra["quality_score"] < 40
        assert len(nut_ultra["substitutions"]) >= 3
        assert any("ultraprocessados" in a.lower() for a in nut_ultra["alerts"])
    finally:
        app.dependency_overrides.clear()
        eng2.dispose()
