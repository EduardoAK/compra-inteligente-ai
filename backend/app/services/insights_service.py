from collections import defaultdict
from datetime import datetime, timezone
import json

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.entities import AIAnalysis, Invoice, InvoiceItem, Product, Recommendation, User
from app.schemas.analytics import (
    CategoryTrendOut,
    FinancialScoreOut,
    RecommendationOut,
    RecurringProductOut,
    SmartAnalysisResponse,
)
from app.schemas.nutrition import ScoreCriterionOut
from app.services.finance_engine import compute_finance_summary, previous_month_ref, to_brt
from app.services.nutrition_engine import NUTRITION_DISCLAIMER, compute_nutrition_summary


def _compute_financial_score(finance) -> FinancialScoreOut:
    if finance.invoice_count_total == 0:
        return FinancialScoreOut(
            score=0,
            label="Sem dados registrados",
            has_sufficient_data=False,
            criteria=[],
        )

    # 1. Respeito ao orçamento (até 40 pts)
    used_pct = finance.budget.used_pct
    if used_pct <= 80.0:
        pts_budget = 40.0
    elif used_pct <= 100.0:
        pts_budget = round(40.0 - ((used_pct - 80.0) / 20.0) * 18.0, 1)
    else:
        over = min(50.0, used_pct - 100.0)
        pts_budget = round(max(0.0, 22.0 - (over / 50.0) * 22.0), 1)

    # 2. Evolução dos gastos vs. mês anterior (até 25 pts)
    if finance.month_change_pct is None:
        pts_trend = 20.0
        trend_desc = "Sem mês anterior registrado para comparação direta (pontuação base neutra aplicada)."
    elif finance.month_change_pct <= 0:
        pts_trend = 25.0
        trend_desc = f"Redução ou estabilidade de {finance.month_change_pct:.1f}% frente ao mês anterior."
    elif finance.month_change_pct <= 10.0:
        pts_trend = 20.0
        trend_desc = f"Aumento moderado de {finance.month_change_pct:.1f}% frente ao mês anterior."
    else:
        penalty = min(20.0, ((finance.month_change_pct - 10.0) / 40.0) * 20.0)
        pts_trend = round(max(5.0, 20.0 - penalty), 1)
        trend_desc = f"Aumento expressivo de {finance.month_change_pct:.1f}% frente ao mês anterior."

    # 3. Distribuição equilibrada entre categorias (até 20 pts)
    top_cat_pct = finance.category_breakdown[0].percentage if finance.category_breakdown else 0.0
    if top_cat_pct <= 35.0:
        pts_dist = 20.0
    elif top_cat_pct <= 60.0:
        pts_dist = round(20.0 - ((top_cat_pct - 35.0) / 25.0) * 10.0, 1)
    else:
        pts_dist = 8.0

    # 4. Eficiência em comparação de preços (até 15 pts)
    if not finance.price_comparisons:
        pts_price = 12.0
        price_desc = "Ainda não há produtos repetidos suficientes para comparar variação de preços."
    else:
        paying_above_min = sum(
            1 for cmp in finance.price_comparisons if cmp.latest_price > cmp.min_price * 1.05
        )
        ratio_ok = 1.0 - (paying_above_min / len(finance.price_comparisons))
        pts_price = round(5.0 + ratio_ok * 10.0, 1)
        price_desc = (
            f"{len(finance.price_comparisons)} produto(s) com histórico comparado; "
            f"{paying_above_min} pago(s) acima do menor preço já registrado."
        )

    total_score = int(round(min(100.0, max(0.0, pts_budget + pts_trend + pts_dist + pts_price))))
    if total_score >= 75:
        label = "Saudável"
    elif total_score >= 50:
        label = "Atenção moderada"
    else:
        label = "Risco orçamentário"

    criteria = [
        ScoreCriterionOut(
            name="Respeito ao orçamento mensal",
            points=pts_budget,
            max_points=40.0,
            description=f"{used_pct:.1f}% do orçamento de R$ {finance.budget.limit_amount:.2f} utilizado.",
        ),
        ScoreCriterionOut(
            name="Evolução dos gastos mensais",
            points=pts_trend,
            max_points=25.0,
            description=trend_desc,
        ),
        ScoreCriterionOut(
            name="Distribuição por categoria",
            points=pts_dist,
            max_points=20.0,
            description=(
                f"Maior categoria representa {top_cat_pct:.1f}% do gasto analisado."
                if finance.category_breakdown
                else "Sem categorias registradas."
            ),
        ),
        ScoreCriterionOut(
            name="Eficiência de preços",
            points=pts_price,
            max_points=15.0,
            description=price_desc,
        ),
    ]
    return FinancialScoreOut(score=total_score, label=label, has_sufficient_data=True, criteria=criteria)


def _compute_category_trends(db: Session, user: User, month_ref: str) -> list[CategoryTrendOut]:
    prev_month = previous_month_ref(month_ref)
    invoices = db.scalars(
        select(Invoice)
        .options(joinedload(Invoice.items))
        .where(Invoice.user_id == user.id)
    ).unique().all()

    curr_map: dict[str, float] = defaultdict(float)
    prev_map: dict[str, float] = defaultdict(float)

    for inv in invoices:
        m = to_brt(inv.purchased_at).strftime("%Y-%m")
        if m == month_ref:
            for item in inv.items:
                curr_map[item.financial_category] += item.total_price
        elif m == prev_month:
            for item in inv.items:
                prev_map[item.financial_category] += item.total_price

    all_cats = sorted(set(curr_map.keys()) | set(prev_map.keys()), key=lambda c: curr_map.get(c, 0.0), reverse=True)
    trends: list[CategoryTrendOut] = []
    for cat in all_cats:
        c_val = round(curr_map.get(cat, 0.0), 2)
        p_val = round(prev_map.get(cat, 0.0), 2)
        change_pct = round(((c_val - p_val) / p_val) * 100, 1) if p_val > 0 else None
        trends.append(
            CategoryTrendOut(
                category=cat,
                current_spent=c_val,
                previous_spent=p_val,
                change_pct=change_pct,
            )
        )
    return trends


def _try_llm_executive_summary(
    financial_summary: str,
    nutritional_summary: str,
    key_issues: list[str],
    positive_points: list[str],
) -> str | None:
    """Enriquece apenas o texto executivo com dados agregados anônimos se LLM estiver configurada."""
    if settings.ai_provider == "none" or not settings.ai_api_key.strip():
        return None

    prompt = (
        "Você é um assistente financeiro e alimentar (sem dar diagnósticos médicos). "
        "Com base EXCLUSIVAMENTE nos dados agregados reais abaixo, escreva 1 parágrafo curto (máx 4 frases) "
        "em português brasileiro resumindo a situação e sugerindo o próximo passo prático:\n"
        f"- Resumo financeiro: {financial_summary}\n"
        f"- Resumo nutricional: {nutritional_summary}\n"
        f"- Problemas detectados: {'; '.join(key_issues) or 'Nenhum crítico'}\n"
        f"- Pontos positivos: {'; '.join(positive_points) or 'Em construção'}"
    )
    try:
        if settings.ai_provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.ai_model}:generateContent?key={settings.ai_api_key}"
            )
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        if settings.ai_provider == "openai_compatible":
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.ai_api_key}"},
                    json={"model": settings.ai_model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def generate_smart_analysis(
    db: Session,
    user: User,
    month_ref: str | None = None,
    persist: bool = True,
) -> SmartAnalysisResponse:
    finance = compute_finance_summary(db, user, month_ref=month_ref)
    nutrition = compute_nutrition_summary(db, user, month_ref=finance.month_ref)
    fin_score = _compute_financial_score(finance)
    category_trends = _compute_category_trends(db, user, finance.month_ref)

    recurring_rows = db.execute(
        select(
            Product.id,
            Product.display_name,
            func.count(InvoiceItem.id).label("occ"),
            func.sum(InvoiceItem.total_price).label("spent"),
            func.avg(InvoiceItem.unit_price).label("avg_price"),
        )
        .join(InvoiceItem, InvoiceItem.product_id == Product.id)
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .where(Invoice.user_id == user.id)
        .group_by(Product.id, Product.display_name)
        .having(func.count(InvoiceItem.id) >= 2)
        .order_by(func.count(InvoiceItem.id).desc(), func.sum(InvoiceItem.total_price).desc())
        .limit(8)
    ).all()

    recurring = [
        RecurringProductOut(
            product_id=row.id,
            product_name=row.display_name,
            occurrences=row.occ,
            total_spent=round(float(row.spent or 0.0), 2),
            avg_unit_price=round(float(row.avg_price or 0.0), 2),
        )
        for row in recurring_rows
    ]

    if finance.invoice_count_total == 0:
        return SmartAnalysisResponse(
            month_ref=finance.month_ref,
            generated_at=datetime.now(timezone.utc),
            ai_narrative_mode="local_deterministico",
            has_sufficient_data=False,
            financial_score=fin_score,
            nutritional_score=0,
            nutritional_label="Sem dados registrados",
            financial_summary="Ainda não existem notas fiscais registradas para calcular tendências financeiras.",
            nutritional_summary="Ainda não existem alimentos registrados para análise nutricional.",
            executive_summary="Importe uma nota fiscal via QR Code, XML, cadastro manual ou nota de demonstração para desbloquear a Análise Inteligente.",
            key_issues=[],
            positive_points=[],
            improvement_suggestions=[
                "Escaneie sua primeira NFC-e ou carregue uma nota de demonstração na página Escanear Nota Fiscal."
            ],
            category_trends=[],
            recurring_products=[],
            recommendations=[],
            nutritional_disclaimer=NUTRITION_DISCLAIMER,
        )

    # Construção de resumos reais a partir dos dados calculados
    fin_parts = [
        f"No mês {finance.month_ref}, seus gastos registrados somam R$ {finance.month_total:.2f} "
        f"em {finance.invoice_count_month} compra(s) (ticket médio de R$ {finance.average_ticket:.2f})."
    ]
    if finance.month_change_pct is not None:
        direction = "aumentaram" if finance.month_change_pct > 0 else "reduziram"
        fin_parts.append(
            f"Os gastos {direction} {abs(finance.month_change_pct):.1f}% em comparação ao mês anterior (R$ {finance.previous_month_total:.2f})."
        )
    if finance.category_breakdown:
        top_cat = finance.category_breakdown[0]
        fin_parts.append(
            f"A categoria que mais consumiu orçamento foi {top_cat.category} ({top_cat.percentage:.1f}% — R$ {top_cat.total_spent:.2f})."
        )
    financial_summary = " ".join(fin_parts)

    if nutrition.has_sufficient_data:
        nutritional_summary = (
            f"Foram analisados {nutrition.food_items_analyzed} item(ns) alimentício(s) "
            f"com índice de qualidade nutricional de {nutrition.quality_score}/100 ({nutrition.quality_label}). "
            f"Alimentos in natura e proteínas representaram {nutrition.fresh_and_protein_share_pct:.1f}% dos itens, "
            f"ultraprocessados somaram {nutrition.ultraprocessed_share_pct:.1f}% e bebidas açucaradas/doces {nutrition.sugary_drinks_and_sweets_share_pct:.1f}%."
        )
    else:
        nutritional_summary = "Não há itens alimentícios classificados suficientes neste período."

    key_issues: list[str] = []
    positive_points: list[str] = []
    improvements: list[str] = []
    recommendations: list[RecommendationOut] = []

    # Regras inteligentes sobre orçamento e tendência
    if finance.budget.status == "excedido":
        msg = f"Orçamento mensal excedido em R$ {abs(finance.budget.remaining_amount):.2f}."
        key_issues.append(msg)
        recommendations.append(
            RecommendationOut(
                domain="financial",
                priority="alta",
                title="Orçamento mensal ultrapassado",
                message=finance.budget.alert_message + " Priorize itens essenciais nas próximas idas ao mercado.",
                impact_note="Controle imediato de fluxo mensal",
            )
        )
    elif finance.budget.status == "alerta":
        key_issues.append(finance.budget.alert_message)
        recommendations.append(
            RecommendationOut(
                domain="financial",
                priority="alta",
                title="Proximidade do limite do orçamento",
                message=finance.budget.alert_message + " Planeje uma lista fechada antes da próxima compra.",
                impact_note=f"Restam R$ {finance.budget.remaining_amount:.2f} no teto mensal",
            )
        )
    else:
        positive_points.append(
            f"Orçamento sob controle: apenas {finance.budget.used_pct:.1f}% do limite mensal utilizado."
        )

    if finance.month_change_pct is not None and finance.month_change_pct >= 15.0:
        key_issues.append(
            f"Crescimento de {finance.month_change_pct:.1f}% nos gastos frente ao mês anterior."
        )

    # Aumento por categoria
    for trend in category_trends:
        if trend.change_pct is not None and trend.change_pct >= 20.0 and trend.current_spent >= 20.0:
            key_issues.append(
                f"Aumento de {trend.change_pct:.1f}% na categoria {trend.category} "
                f"(de R$ {trend.previous_spent:.2f} para R$ {trend.current_spent:.2f})."
            )
            recommendations.append(
                RecommendationOut(
                    domain="financial",
                    priority="media",
                    title=f"Alta nos gastos com {trend.category}",
                    message=(
                        f"Seus gastos em {trend.category} subiram {trend.change_pct:.1f}% neste mês. "
                        "Revise marcas ou aproveite embalagens econômicas apenas para itens de uso recorrente."
                    ),
                    impact_note=f"Gasto atual: R$ {trend.current_spent:.2f}",
                )
            )

    # Possíveis desperdícios e eficiência de preços
    for cmp in finance.price_comparisons[:3]:
        if cmp.latest_price > cmp.min_price * 1.08:
            diff = round(cmp.latest_price - cmp.min_price, 2)
            key_issues.append(
                f"{cmp.product_name} foi pago a R$ {cmp.latest_price:.2f} recentemente, acima do menor preço já registrado (R$ {cmp.min_price:.2f} em {cmp.cheapest_establishment})."
            )
            recommendations.append(
                RecommendationOut(
                    domain="financial",
                    priority="media",
                    title=f"Economia potencial em {cmp.product_name}",
                    message=(
                        f"Você já encontrou {cmp.product_name} por R$ {cmp.min_price:.2f} em {cmp.cheapest_establishment} "
                        f"(diferença de R$ {diff:.2f} por unidade frente à compra mais recente)."
                    ),
                    impact_note=f"Variação observada de {cmp.variation_pct:.1f}%",
                )
            )
            improvements.append(
                f"Compare preços de itens recorrentes como {cmp.product_name} antes de comprar em {cmp.latest_establishment}."
            )

    # Produtos de maior gasto
    if finance.top_products_by_spend:
        top_prod = finance.top_products_by_spend[0]
        improvements.append(
            f"O item de maior impacto no orçamento foi {top_prod.product_name} (R$ {top_prod.total_spent:.2f}); avalie alternativas ou compras em promoção."
        )

    # Integração com alertas e destaques nutricionais
    key_issues.extend(nutrition.alerts)
    positive_points.extend(nutrition.highlights)

    if nutrition.ultraprocessed_share_pct >= 25.0 or nutrition.sugary_drinks_and_sweets_share_pct >= 20.0:
        recommendations.append(
            RecommendationOut(
                domain="nutritional",
                priority="alta",
                title="Reduzir ultraprocessados e bebidas açucaradas",
                message=(
                    "Ultraprocessados, doces e bebidas açucaradas pesaram na cesta e também elevam o gasto por compra. "
                    "Substituir parte desses itens por frutas e preparações simples melhora o equilíbrio nutricional e reduz despesas."
                ),
                impact_note="Duplo ganho: qualidade nutricional e economia",
            )
        )

    if nutrition.fresh_produce_variety_count < 2 and nutrition.has_sufficient_data:
        recommendations.append(
            RecommendationOut(
                domain="nutritional",
                priority="media",
                title="Ampliar variedade de frutas e verduras",
                message=(
                    "Foram identificados poucos itens distintos de hortifruti nas compras registradas. "
                    "Inclua 2 a 3 opções de frutas ou legumes da estação na próxima lista."
                ),
                impact_note="Aumenta variedade alimentar sem elevar muito o ticket",
            )
        )

    for swap in nutrition.substitutions[:2]:
        improvements.append(
            f"Troca sugerida para {swap.purchased_item}: {swap.suggested_swap} ({swap.reason})."
        )

    if not recommendations:
        recommendations.append(
            RecommendationOut(
                domain="financial",
                priority="baixa",
                title="Manter rotina equilibrada de compras",
                message="Suas compras estão dentro do orçamento e com bom equilíbrio entre categorias. Continue registrando notas para acompanhar evolução de preços.",
                impact_note="Consistência mensal",
            )
        )

    llm_text = _try_llm_executive_summary(financial_summary, nutritional_summary, key_issues, positive_points)
    ai_mode = "llm_enriquecido" if llm_text else "local_deterministico"
    executive_summary = llm_text or f"{financial_summary} {nutritional_summary}"

    if persist:
        analysis_row = AIAnalysis(
            user_id=user.id,
            month_ref=finance.month_ref,
            financial_score=fin_score.score,
            nutritional_score=nutrition.quality_score,
            financial_summary=financial_summary,
            nutritional_summary=nutritional_summary,
            criteria_breakdown_json=json.dumps(
                {
                    "financial_criteria": [c.model_dump() for c in fin_score.criteria],
                    "nutritional_criteria": [c.model_dump() for c in nutrition.score_criteria],
                },
                ensure_ascii=False,
            ),
        )
        db.add(analysis_row)
        db.flush()

        for rec in recommendations:
            db.add(
                Recommendation(
                    analysis_id=analysis_row.id,
                    domain=rec.domain,
                    priority=rec.priority,
                    title=rec.title[:160],
                    message=rec.message,
                    impact_note=rec.impact_note[:200] if rec.impact_note else None,
                )
            )
        db.commit()

    return SmartAnalysisResponse(
        month_ref=finance.month_ref,
        generated_at=datetime.now(timezone.utc),
        ai_narrative_mode=ai_mode,
        has_sufficient_data=True,
        financial_score=fin_score,
        nutritional_score=nutrition.quality_score,
        nutritional_label=nutrition.quality_label,
        financial_summary=financial_summary,
        nutritional_summary=nutritional_summary,
        executive_summary=executive_summary,
        key_issues=key_issues,
        positive_points=positive_points,
        improvement_suggestions=improvements,
        category_trends=category_trends,
        recurring_products=recurring,
        recommendations=recommendations,
        nutritional_disclaimer=NUTRITION_DISCLAIMER,
    )
