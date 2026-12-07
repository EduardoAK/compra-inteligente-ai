from collections import defaultdict
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Category, Invoice, InvoiceItem, User
from app.schemas.nutrition import (
    FoodSubstitutionOut,
    NutritionGroupBreakdownOut,
    NutritionSummaryResponse,
    ScoreCriterionOut,
)
from app.services.finance_engine import current_month_ref, to_brt

NUTRITION_DISCLAIMER = (
    "Indicador educativo baseado exclusivamente nas categorias dos alimentos registrados nas notas fiscais. "
    "Não constitui diagnóstico médico, não presume condições de saúde e não substitui avaliação clínica ou nutricional individual."
)

NON_FOOD_FIN_CATEGORIES = {"Higiene pessoal", "Limpeza"}

SWAP_SUGGESTIONS: list[tuple[tuple[str, ...], str, str]] = [
    (
        ("refrigerante", "coca", "guarana", "fanta", "pepsi", "sprite"),
        "Água com gás com limão ou suco natural da fruta sem adição de açúcar",
        "Reduz açúcares adicionados e aditivos em bebidas de consumo frequente.",
    ),
    (
        ("nectar", "suco", "toddynho", "achocolatado"),
        "Fruta in natura ou leite/iogurte natural batido com fruta",
        "Preserva fibras e evita excesso de açúcar líquido de néctares prontos.",
    ),
    (
        ("salgadinho", "chips", "doritos", "cheetos"),
        "Milho de pipoca caseira, castanhas ou cenoura/pepino em palitos",
        "Diminui o consumo de sódio, gorduras refinadas e ultraprocessados.",
    ),
    (
        ("biscoito recheado", "bolacha recheada", "bisc rech", "wafer"),
        "Frutas frescas com aveia ou iogurte natural sem açúcar",
        "Aumenta saciedade com menor densidade de açúcares simples.",
    ),
    (
        ("salsicha", "mortadela", "linguica", "presunto", "nuggets", "hamburguer"),
        "Peito de frango, ovos ou cortes magros in natura preparados em casa",
        "Prioriza fontes proteicas minimamente processadas com menos sódio e conservantes.",
    ),
    (
        ("lasanha", "pizza", "miojo", "macarrao instantaneo"),
        "Arroz, feijão e legumes cozidos ou macarrão tradicional com molho de tomate caseiro",
        "Reduz aditivos industriais mantendo refeições práticas.",
    ),
]


def _find_swap(raw_description: str, nutritional_category: str) -> FoodSubstitutionOut | None:
    lower = raw_description.lower()
    for keywords, swap, reason in SWAP_SUGGESTIONS:
        if any(kw in lower for kw in keywords):
            return FoodSubstitutionOut(
                purchased_item=raw_description,
                nutritional_category=nutritional_category,
                suggested_swap=swap,
                reason=reason,
            )

    if nutritional_category == "Alimentos ultraprocessados":
        return FoodSubstitutionOut(
            purchased_item=raw_description,
            nutritional_category=nutritional_category,
            suggested_swap="Preparações caseiras com ingredientes minimamente processados",
            reason="Reduz a participação de alimentos ultraprocessados na cesta de compras.",
        )
    if nutritional_category in {"Bebidas açucaradas", "Doces"}:
        return FoodSubstitutionOut(
            purchased_item=raw_description,
            nutritional_category=nutritional_category,
            suggested_swap="Frutas frescas ou bebidas sem açúcar adicionado",
            reason="Ajuda a equilibrar o consumo de açúcares adicionados nas compras.",
        )
    return None


def compute_nutrition_summary(
    db: Session,
    user: User,
    month_ref: str | None = None,
) -> NutritionSummaryResponse:
    target_month = month_ref or current_month_ref()

    invoices = db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.items))
        .where(Invoice.user_id == user.id)
        .order_by(Invoice.purchased_at.desc())
    ).unique().all()

    month_invoices = [
        inv for inv in invoices if to_brt(inv.purchased_at).strftime("%Y-%m") == target_month
    ]
    scope_invoices = month_invoices if month_invoices else invoices

    categories_db = db.scalars(select(Category).where(Category.kind == "nutritional")).all()
    color_by_cat = {c.name: c.color_hex for c in categories_db}

    all_items: list[InvoiceItem] = [item for inv in scope_invoices for item in inv.items]
    food_items: list[InvoiceItem] = []
    non_food_excluded = 0
    unknown_count = 0

    for item in all_items:
        if item.financial_category in NON_FOOD_FIN_CATEGORIES and item.nutritional_category == "Outros":
            non_food_excluded += 1
            continue
        if item.nutritional_category == "Outros" and item.classification_confidence in {"desconhecida", "estimada"}:
            unknown_count += 1
        food_items.append(item)

    if not food_items:
        return NutritionSummaryResponse(
            month_ref=target_month,
            has_sufficient_data=False,
            quality_score=0,
            quality_label="Dados insuficientes",
            food_items_analyzed=0,
            non_food_items_excluded=non_food_excluded,
            unknown_items_count=unknown_count,
            fresh_produce_variety_count=0,
            protein_items_count=0,
            ultraprocessed_share_pct=0.0,
            sugary_drinks_and_sweets_share_pct=0.0,
            fresh_and_protein_share_pct=0.0,
            group_breakdown=[],
            score_criteria=[],
            highlights=[],
            alerts=["Registre ao menos uma nota fiscal com alimentos identificados para gerar a análise nutricional."],
            substitutions=[],
            disclaimer=NUTRITION_DISCLAIMER,
        )

    group_agg: dict[str, dict] = defaultdict(lambda: {"count": 0, "spent": 0.0})
    distinct_fresh: set[str] = set()
    distinct_food_groups: set[str] = set()
    protein_items_count = 0

    for item in food_items:
        cat = item.nutritional_category
        group_agg[cat]["count"] += 1
        group_agg[cat]["spent"] += item.total_price
        if cat != "Outros":
            distinct_food_groups.add(cat)
        if cat in {"Frutas", "Verduras e legumes"}:
            distinct_fresh.add(item.raw_description.strip().upper())
        if cat == "Proteínas":
            protein_items_count += 1

    total_food_count = len(food_items)
    fresh_and_protein_count = (
        group_agg["Frutas"]["count"]
        + group_agg["Verduras e legumes"]["count"]
        + group_agg["Proteínas"]["count"]
    )
    ultraprocessed_count = group_agg["Alimentos ultraprocessados"]["count"]
    sugary_and_sweets_count = group_agg["Bebidas açucaradas"]["count"] + group_agg["Doces"]["count"]

    fresh_and_protein_pct = round((fresh_and_protein_count / total_food_count) * 100, 1)
    ultraprocessed_pct = round((ultraprocessed_count / total_food_count) * 100, 1)
    sugary_and_sweets_pct = round((sugary_and_sweets_count / total_food_count) * 100, 1)

    # Critérios transparentes (0 a 100 pontos)
    # 1. Alimentos in natura/proteínas (até 35 pts: >= 50% atinge pontuação máxima)
    pts_fresh_protein = round(min(35.0, (fresh_and_protein_pct / 50.0) * 35.0), 1)
    # 2. Controle de ultraprocessados (até 25 pts: 0% = 25 pts; >= 50% = 0 pts)
    pts_ultra = round(max(0.0, 25.0 * (1.0 - (ultraprocessed_pct / 50.0))), 1)
    # 3. Controle de bebidas açucaradas e doces (até 20 pts: 0% = 20 pts; >= 40% = 0 pts)
    pts_sugar = round(max(0.0, 20.0 * (1.0 - (sugary_and_sweets_pct / 40.0))), 1)
    # 4. Variedade alimentar (até 20 pts: até 10 pts por variedade de frutas/verduras e 10 pts por grupos distintos)
    pts_variety_fresh = min(10.0, len(distinct_fresh) * 2.5)
    healthy_groups_present = len(
        distinct_food_groups & {"Frutas", "Verduras e legumes", "Proteínas", "Carboidratos", "Laticínios"}
    )
    pts_variety_groups = min(10.0, healthy_groups_present * 2.0)
    pts_variety = round(pts_variety_fresh + pts_variety_groups, 1)

    quality_score = int(round(min(100.0, max(0.0, pts_fresh_protein + pts_ultra + pts_sugar + pts_variety))))
    if quality_score >= 75:
        quality_label = "Equilibrada"
    elif quality_score >= 50:
        quality_label = "Moderada"
    else:
        quality_label = "Atenção ao equilíbrio"

    score_criteria = [
        ScoreCriterionOut(
            name="Base in natura e proteínas",
            points=pts_fresh_protein,
            max_points=35.0,
            description=f"{fresh_and_protein_pct:.1f}% dos itens alimentícios são frutas, verduras, legumes ou proteínas.",
        ),
        ScoreCriterionOut(
            name="Moderação de ultraprocessados",
            points=pts_ultra,
            max_points=25.0,
            description=f"Participação de {ultraprocessed_pct:.1f}% de alimentos ultraprocessados na cesta.",
        ),
        ScoreCriterionOut(
            name="Controle de bebidas açucaradas e doces",
            points=pts_sugar,
            max_points=20.0,
            description=f"Participação de {sugary_and_sweets_pct:.1f}% de bebidas açucaradas e doces.",
        ),
        ScoreCriterionOut(
            name="Variedade de grupos e hortifruti",
            points=pts_variety,
            max_points=20.0,
            description=(
                f"{len(distinct_fresh)} item(ns) distinto(s) de frutas/verduras e "
                f"{healthy_groups_present} grupo(s) básicos presentes."
            ),
        ),
    ]

    group_breakdown = [
        NutritionGroupBreakdownOut(
            category=cat,
            items_count=vals["count"],
            total_spent=round(vals["spent"], 2),
            percentage_of_food=round((vals["count"] / total_food_count) * 100, 1),
            color_hex=color_by_cat.get(cat, "#64748B"),
        )
        for cat, vals in sorted(group_agg.items(), key=lambda kv: kv[1]["count"], reverse=True)
    ]

    highlights: list[str] = []
    alerts: list[str] = []

    if protein_items_count > 0:
        highlights.append(f"Presença de {protein_items_count} ocorrência(s) de alimentos fontes de proteínas.")
    if len(distinct_fresh) >= 3:
        highlights.append(f"Boa variedade de hortifruti registrada ({len(distinct_fresh)} frutas/verduras distintas).")
    if ultraprocessed_pct <= 15.0:
        highlights.append("Baixa participação de alimentos ultraprocessados nas compras analisadas.")

    if ultraprocessed_pct >= 25.0:
        alerts.append(
            f"Excesso de alimentos ultraprocessados identificado ({ultraprocessed_pct:.1f}% dos itens alimentícios)."
        )
    if len(distinct_fresh) < 2:
        alerts.append(
            "Baixa variedade de frutas, verduras e legumes registrada nas compras deste período."
        )
    if group_agg["Bebidas açucaradas"]["count"] >= 1:
        alerts.append(
            f"Foram registradas {group_agg['Bebidas açucaradas']['count']} compra(s) de bebidas açucaradas."
        )
    if protein_items_count == 0:
        alerts.append("Nenhuma fonte proteica principal foi identificada nas notas analisadas.")
    if unknown_count > 0:
        alerts.append(
            f"{unknown_count} item(ns) possuem classificação nutricional desconhecida/estimada e podem ser revisados em Produtos."
        )

    substitutions: list[FoodSubstitutionOut] = []
    seen_swaps: set[str] = set()
    for item in food_items:
        if item.nutritional_category in {"Alimentos ultraprocessados", "Bebidas açucaradas", "Doces"}:
            key = item.raw_description.strip().upper()
            if key in seen_swaps:
                continue
            swap = _find_swap(item.raw_description, item.nutritional_category)
            if swap is not None:
                substitutions.append(swap)
                seen_swaps.add(key)

    return NutritionSummaryResponse(
        month_ref=target_month,
        has_sufficient_data=True,
        quality_score=quality_score,
        quality_label=quality_label,
        food_items_analyzed=total_food_count,
        non_food_items_excluded=non_food_excluded,
        unknown_items_count=unknown_count,
        fresh_produce_variety_count=len(distinct_fresh),
        protein_items_count=protein_items_count,
        ultraprocessed_share_pct=ultraprocessed_pct,
        sugary_drinks_and_sweets_share_pct=sugary_and_sweets_pct,
        fresh_and_protein_share_pct=fresh_and_protein_pct,
        group_breakdown=group_breakdown,
        score_criteria=score_criteria,
        highlights=highlights,
        alerts=alerts,
        substitutions=substitutions[:8],
        disclaimer=NUTRITION_DISCLAIMER,
    )
