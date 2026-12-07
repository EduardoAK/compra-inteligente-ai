from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import app
from app.services.ai_classifier import analyze_product_description


def _setup_client(tmp_path: Path) -> tuple[TestClient, object]:
    db_file = tmp_path / "test_products.db"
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


def test_nlp_expansion_and_classification_rules() -> None:
    cases = [
        ("REFRIG COCA COLA PET 2L", "Bebidas", "Bebidas açucaradas"),
        ("QJO MUSS FATIADO KG", "Laticínios", "Laticínios"),
        ("DET LIQ YPE 500ML", "Limpeza", "Outros"),
        ("PEITO FRANGO RESF KG", "Carnes", "Proteínas"),
        ("BANANA PRATA KG", "Hortifruti", "Frutas"),
        ("BISC RECH CHOC 130G", "Mercearia", "Doces"),
    ]
    for desc, expected_fin, expected_nut in cases:
        res = analyze_product_description(desc)
        assert res.financial_category == expected_fin, f"Falha financeira em {desc}"
        assert res.nutritional_category == expected_nut, f"Falha nutricional em {desc}"
        assert res.confidence in {"alta", "media"}


def test_unknown_product_does_not_invent_nutrition() -> None:
    res = analyze_product_description("ITEM GENERICO COD 998877")
    assert res.financial_category == "Outros"
    assert res.nutritional_category == "Outros"
    assert res.confidence == "desconhecida"


def test_manual_correction_persists_and_learns_for_future_invoices(tmp_path: Path) -> None:
    client, eng = _setup_client(tmp_path)
    try:
        # 1. Cria nota manual com item desconhecido
        inv1 = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado Teste IA",
                "items": [
                    {"raw_description": "MIX SPECIAL DA CASA 300G", "quantity": 1, "unit": "UN", "unit_price": 14.50}
                ],
            },
        )
        assert inv1.status_code == 201
        item1 = inv1.json()["items"][0]
        assert item1["classification_confidence"] == "desconhecida"

        # 2. Corrige manualmente o produto
        prod_id = item1["product_id"]
        patch_resp = client.patch(
            f"/api/v1/products/{prod_id}/classification",
            json={
                "financial_category": "Hortifruti",
                "nutritional_category": "Verduras e legumes",
            },
        )
        assert patch_resp.status_code == 200
        patched = patch_resp.json()
        assert patched["user_corrected"] is True
        assert patched["classification_source"] == "manual"
        assert patched["financial_category"] == "Hortifruti"

        # 3. Nova nota com o mesmo item deve aplicar automaticamente a correção aprendida
        inv2 = client.post(
            "/api/v1/invoices/manual",
            json={
                "establishment_name": "Mercado Teste IA 2",
                "items": [
                    {"raw_description": "MIX SPECIAL DA CASA 300G", "quantity": 2, "unit": "UN", "unit_price": 15.00}
                ],
            },
        )
        assert inv2.status_code == 201
        item2 = inv2.json()["items"][0]
        assert item2["financial_category"] == "Hortifruti"
        assert item2["nutritional_category"] == "Verduras e legumes"
        assert item2["classification_confidence"] == "alta"

        # 4. Categoria inválida deve retornar 422
        invalid_resp = client.patch(
            f"/api/v1/products/{prod_id}/classification",
            json={"financial_category": "Inexistente", "nutritional_category": "Frutas"},
        )
        assert invalid_resp.status_code == 422
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
