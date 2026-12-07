from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.models.entities import Budget, Category, User

FINANCIAL_CATEGORIES: list[tuple[str, str, str, str]] = [
    ("Alimentação", "alimentacao", "Refeições prontas, padaria e alimentos gerais", "#2563EB"),
    ("Bebidas", "bebidas", "Água, sucos, refrigerantes, cafés e bebidas", "#0EA5E9"),
    ("Higiene pessoal", "higiene-pessoal", "Sabonete, creme dental, xampu e cuidados pessoais", "#8B5CF6"),
    ("Limpeza", "limpeza", "Detergente, sabão, desinfetante e utilidades domésticas", "#06B6D4"),
    ("Hortifruti", "hortifruti", "Frutas, verduras, legumes e temperos frescos", "#16A34A"),
    ("Carnes", "carnes", "Bovinos, aves, suínos, peixes e ovos", "#DC2626"),
    ("Laticínios", "laticinios", "Leite, queijos, iogurtes e manteiga", "#F59E0B"),
    ("Mercearia", "mercearia", "Grãos, massas, óleos, farinhas e enlatados", "#EA580C"),
    ("Outros", "outros", "Itens diversos não enquadrados nas categorias anteriores", "#64748B"),
]

NUTRITIONAL_CATEGORIES: list[tuple[str, str, str, str]] = [
    ("Frutas", "frutas", "Frutas frescas e minimamente processadas", "#16A34A"),
    ("Verduras e legumes", "verduras-e-legumes", "Hortaliças, folhas e vegetais in natura", "#22C55E"),
    ("Proteínas", "proteinas", "Carnes, ovos, peixes e leguminosas proteicas", "#2563EB"),
    ("Carboidratos", "carboidratos", "Arroz, pães, massas, tubérculos e cereais", "#F59E0B"),
    ("Laticínios", "laticinios-nutri", "Leites, queijos e derivados lácteos", "#0EA5E9"),
    ("Alimentos ultraprocessados", "alimentos-ultraprocessados", "Salgadinhos, embutidos, congelados e industrializados", "#DC2626"),
    ("Bebidas açucaradas", "bebidas-acucaradas", "Refrigerantes, néctares e bebidas com adição de açúcar", "#EF4444"),
    ("Doces", "doces", "Chocolates, biscoitos recheados, sobremesas e açúcares", "#EC4899"),
    ("Outros", "outros-nutri", "Itens não alimentícios ou de composição nutricional desconhecida", "#64748B"),
]


def seed_initial_data(db: Session) -> User:
    """Garante usuário local, categorias obrigatórias e orçamento inicial."""
    user = db.scalar(select(User).order_by(User.id.asc()))
    if user is None:
        user = User(name="Consumidor Local", default_monthly_budget=1800.0, alert_threshold_pct=80.0)
        db.add(user)
        db.flush()

    existing = {
        (cat.name, cat.kind)
        for cat in db.scalars(select(Category)).all()
    }

    for name, slug, desc, color in FINANCIAL_CATEGORIES:
        if (name, "financial") not in existing:
            db.add(Category(name=name, kind="financial", slug=slug, description=desc, color_hex=color))

    for name, slug, desc, color in NUTRITIONAL_CATEGORIES:
        if (name, "nutritional") not in existing:
            db.add(Category(name=name, kind="nutritional", slug=slug, description=desc, color_hex=color))

    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    budget = db.scalar(
        select(Budget).where(Budget.user_id == user.id, Budget.month_ref == current_month)
    )
    if budget is None:
        db.add(
            Budget(
                user_id=user.id,
                month_ref=current_month,
                limit_amount=user.default_monthly_budget,
                alert_threshold_pct=user.alert_threshold_pct,
            )
        )

    db.commit()
    db.refresh(user)
    return user


def init_db() -> None:
    """Cria tabelas configuradas e popula dados essenciais."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
