from dataclasses import dataclass
import json
import re
import unicodedata

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import ProductCorrection
from app.schemas.products import VALID_FINANCIAL_CATEGORIES, VALID_NUTRITIONAL_CATEGORIES

ABBREVIATIONS: dict[str, str] = {
    "refrig": "refrigerante",
    "refr": "refrigerante",
    "qjo": "queijo",
    "muss": "mussarela",
    "det": "detergente",
    "liq": "liquido",
    "bisc": "biscoito",
    "bol": "bolacha",
    "rech": "recheado",
    "choc": "chocolate",
    "resf": "resfriado",
    "cong": "congelado",
    "iog": "iogurte",
    "desinf": "desinfetante",
    "sab": "sabao",
    "sabon": "sabonete",
    "cr": "creme",
    "dent": "dental",
    "mort": "mortadela",
    "pres": "presunto",
    "ling": "linguica",
    "sals": "salsicha",
    "mac": "macarrao",
    "feij": "feijao",
    "leit": "leite",
    "int": "integral",
    "desn": "desnatado",
    "manteig": "manteiga",
    "marg": "margarina",
    "acuc": "acucar",
    "suc": "suco",
    "nect": "nectar",
    "ag": "agua",
    "tom": "tomate",
    "bat": "batata",
    "ceb": "cebola",
    "cen": "cenoura",
    "ban": "banana",
    "lar": "laranja",
    "frang": "frango",
    "bov": "bovino",
    "suin": "suino",
    "hig": "higienico",
    "pap": "papel",
    "shamp": "shampoo",
    "condic": "condicionador",
    "desod": "desodorante",
    "amaci": "amaciante",
    "alvej": "alvejante",
    "temp": "tempero",
    "extr": "extrato",
    "mol": "molho",
    "salg": "salgadinho",
    "las": "lasanha",
    "hamb": "hamburguer",
    "nug": "nuggets",
    "sorv": "sorvete",
    "paoz": "pao",
    "ferm": "fermentado",
}

NOISE_TOKENS = {"kg", "g", "gr", "mg", "ml", "l", "lt", "un", "und", "pct", "cx", "pet", "tp1", "t1", "c"}

# Mapeamento (categoria_financeira, categoria_nutricional) por palavras-chave ponderadas
# Cada entrada: (lista_palavras_ou_frases, fin_cat, nut_cat, peso_base)
TAXONOMY_RULES: list[tuple[tuple[str, ...], str, str, float]] = [
    # Higiene pessoal (não alimentício -> nutricional Outros com confiança alta)
    (
        (
            "sabonete", "creme dental", "pasta dente", "escova dental", "fio dental",
            "shampoo", "xampu", "condicionador", "desodorante", "papel higienico",
            "absorvente", "fralda", "barbear", "cotonete", "protetor solar", "hidratante",
        ),
        "Higiene pessoal",
        "Outros",
        3.0,
    ),
    # Limpeza (não alimentício -> nutricional Outros com confiança alta)
    (
        (
            "detergente", "sabao po", "sabao em po", "sabao barra", "amaciante", "agua sanitaria",
            "desinfetante", "alvejante", "limpa vidro", "esponja", "multiuso", "saco lixo",
            "papel toalha", "lustra moveis", "inseticida", "alcool limpeza", "lava louca",
        ),
        "Limpeza",
        "Outros",
        3.0,
    ),
    # Bebidas açucaradas
    (
        (
            "refrigerante", "coca cola", "guarana", "fanta", "pepsi", "sprite",
            "nectar", "suco caixinha", "suco nectar", "refresco po", "energetico",
            "cha gelado", "isotônico", "isotonico", "achocolatado pronto", "toddynho",
        ),
        "Bebidas",
        "Bebidas açucaradas",
        3.0,
    ),
    # Bebidas não açucaradas / neutras
    (
        (
            "agua mineral", "agua com gas", "agua sem gas", "cafe torrado", "cafe moido",
            "cafe soluvel", "cha mate", "cha camomila", "suco integral", "agua coco",
            "cerveja", "vinho",
        ),
        "Bebidas",
        "Outros",
        2.4,
    ),
    # Frutas (Hortifruti)
    (
        (
            "banana", "maca", "laranja", "mamao", "melancia", "melao", "uva", "morango",
            "abacaxi", "manga", "limao", "abacate", "pera", "kiwi", "tangerina", "mexerica",
            "goiaba", "maracuja", "ameixa", "pessego", "caqui",
        ),
        "Hortifruti",
        "Frutas",
        2.8,
    ),
    # Verduras e legumes (Hortifruti)
    (
        (
            "tomate", "cebola", "alho", "batata", "cenoura", "alface", "brocolis",
            "couve", "rucula", "espinafre", "abobrinha", "berinjela", "pimentao",
            "pepino", "repolho", "beterraba", "mandioca", "inhame", "chuchu",
            "vagem", "quiabo", "abobora", "cheiro verde", "salsinha", "coentro",
        ),
        "Hortifruti",
        "Verduras e legumes",
        2.8,
    ),
    # Carnes & Proteínas
    (
        (
            "frango", "peito frango", "coxa sobrecoxa", "file frango", "carne bovina",
            "patinho", "alcatra", "coxao mole", "acem", "costela", "carne moida",
            "picanha", "lombo suino", "bisteca", "file peixe", "tilapia", "salmao",
            "sardinha", "atum", "ovos", "ovo branco", "ovo caipira",
        ),
        "Carnes",
        "Proteínas",
        2.8,
    ),
    # Embutidos / Carnes ultraprocessadas
    (
        (
            "salsicha", "mortadela", "linguica", "presunto", "salame", "peito peru",
            "hamburguer", "nuggets", "empanado", "bacon",
        ),
        "Carnes",
        "Alimentos ultraprocessados",
        2.9,
    ),
    # Laticínios
    (
        (
            "leite integral", "leite desnatado", "leite semidesnatado", "leite uht", "leite",
            "queijo", "mussarela", "prato", "requeijao", "iogurte", "manteiga",
            "creme leite", "ricota", "cottage", "coalhada",
        ),
        "Laticínios",
        "Laticínios",
        2.7,
    ),
    # Doces
    (
        (
            "chocolate", "bombom", "biscoito recheado", "bolacha recheada", "sorvete",
            "doce leite", "goiabada", "bala", "chiclete", "pudim", "leite condensado",
            "achocolatado", "nutella", "acucar", "bolo pronto", "wafer",
        ),
        "Mercearia",
        "Doces",
        2.8,
    ),
    # Ultraprocessados de mercearia / congelados
    (
        (
            "salgadinho", "chips", "doritos", "cheetos", "macarrao instantaneo", "miojo",
            "lasanha", "lasanha congelado", "lasanha congelada", "pizza congelada", "pizza congelado",
            "margarina", "tempero pronto", "caldo galinha", "maionese", "ketchup",
            "batata palha", "cereal matinal",
        ),
        "Alimentação",
        "Alimentos ultraprocessados",
        2.9,
    ),
    # Proteínas vegetais de mercearia
    (
        ("feijao", "lentilha", "grao bico", "ervilha", "soja", "amendoim", "castanha"),
        "Mercearia",
        "Proteínas",
        2.6,
    ),
    # Carboidratos / Mercearia e Padaria
    (
        (
            "arroz", "macarrao", "espaguete", "farinha trigo", "farinha mandioca",
            "fuba", "aveia", "granola", "pao frances", "pao forma", "pao integral",
            "torrada", "tapioca", "cuscuz", "biscoito agua sal", "milho pipoca",
        ),
        "Mercearia",
        "Carboidratos",
        2.6,
    ),
    # Outros itens de mercearia (óleos, temperos, sal)
    (
        ("azeite", "oleo soja", "sal refinado", "vinagre", "extrato tomate", "molho tomate"),
        "Mercearia",
        "Outros",
        2.2,
    ),
    # Padaria / Alimentação pronta
    (
        ("marmita", "lanche", "sanduiche", "salgado assado", "coxinha", "pastel", "pao queijo"),
        "Alimentação",
        "Carboidratos",
        2.1,
    ),
]


@dataclass
class ClassificationResult:
    raw_description: str
    expanded_text: str
    tokens: list[str]
    financial_category: str
    nutritional_category: str
    confidence: str  # alta | media | estimada | desconhecida
    source: str      # manual | ia_regras | ia_llm
    explanation: str


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def preprocess_product_text(raw_description: str) -> tuple[str, list[str]]:
    """Normaliza descrição de cupom fiscal e expande abreviações de supermercado."""
    cleaned = _strip_accents(raw_description.lower())
    cleaned = re.sub(r"[^a-z0-9\s/]", " ", cleaned)
    raw_tokens = cleaned.split()

    expanded_tokens: list[str] = []
    for tok in raw_tokens:
        # Remove tokens puramente numéricos ou unidades isoladas (ex: 500g, 2l, 12)
        if re.fullmatch(r"\d+[a-z]{0,3}", tok) or tok in NOISE_TOKENS:
            continue
        if "/" in tok:
            parts = [p for p in tok.split("/") if p and not p.isdigit()]
            expanded_tokens.extend(ABBREVIATIONS.get(p, p) for p in parts)
            continue
        expanded_tokens.append(ABBREVIATIONS.get(tok, tok))

    expanded_text = " ".join(expanded_tokens)
    return expanded_text, expanded_tokens


def _try_llm_classification(raw_description: str, expanded_text: str) -> tuple[str, str] | None:
    """Chama LLM externa apenas quando configurada no backend e necessária."""
    if settings.ai_provider == "none" or not settings.ai_api_key.strip():
        return None

    prompt = (
        "Classifique o produto de supermercado abaixo em JSON estrito com as chaves "
        "'financial_category' e 'nutritional_category'.\n"
        f"Categorias financeiras válidas: {sorted(VALID_FINANCIAL_CATEGORIES)}\n"
        f"Categorias nutricionais válidas: {sorted(VALID_NUTRITIONAL_CATEGORIES)}\n"
        f"Produto original: {raw_description}\n"
        f"Texto normalizado: {expanded_text}\n"
        "Responda SOMENTE JSON válido."
    )

    try:
        if settings.ai_provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.ai_model}:generateContent?key={settings.ai_api_key}"
            )
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        elif settings.ai_provider == "openai_compatible":
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.ai_api_key}"},
                    json={
                        "model": settings.ai_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                    },
                )
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
        else:
            return None

        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        data = json.loads(match.group(0))
        fin = data.get("financial_category")
        nut = data.get("nutritional_category")
        if fin in VALID_FINANCIAL_CATEGORIES and nut in VALID_NUTRITIONAL_CATEGORIES:
            return fin, nut
    except Exception:
        return None

    return None


def analyze_product_description(raw_description: str, db: Session | None = None) -> ClassificationResult:
    """Executa pipeline completo: memória de correções -> PLN lexical -> LLM opcional."""
    normalized_key = re.sub(r"\s+", " ", raw_description.strip().upper())[:200]
    expanded_text, tokens = preprocess_product_text(raw_description)

    if db is not None:
        correction = db.scalar(
            select(ProductCorrection).where(ProductCorrection.normalized_name == normalized_key)
        )
        if correction is not None:
            return ClassificationResult(
                raw_description=raw_description,
                expanded_text=expanded_text,
                tokens=tokens,
                financial_category=correction.financial_category,
                nutritional_category=correction.nutritional_category,
                confidence="alta",
                source="manual",
                explanation="Classificação aplicada com base em correção manual anterior do usuário.",
            )

    best_score = 0.0
    best_rule: tuple[str, str] | None = None
    matched_terms: list[str] = []
    token_set = set(tokens)

    for keywords, fin_cat, nut_cat, base_weight in TAXONOMY_RULES:
        rule_score = 0.0
        rule_hits: list[str] = []
        for kw in keywords:
            if " " in kw:
                if kw in expanded_text:
                    rule_score += base_weight + 1.2
                    rule_hits.append(kw)
                else:
                    kw_parts = kw.split()
                    if all(p in token_set for p in kw_parts):
                        rule_score += base_weight + 0.6
                        rule_hits.append(kw)
            else:
                if kw in token_set:
                    rule_score += base_weight
                    rule_hits.append(kw)
                elif any(t.startswith(kw) and len(kw) >= 4 for t in tokens):
                    rule_score += base_weight * 0.75
                    rule_hits.append(kw)

        if rule_score > best_score:
            best_score = rule_score
            best_rule = (fin_cat, nut_cat)
            matched_terms = rule_hits

    if best_rule is not None and best_score >= 2.0:
        confidence = "alta" if best_score >= 2.8 else "media"
        return ClassificationResult(
            raw_description=raw_description,
            expanded_text=expanded_text,
            tokens=tokens,
            financial_category=best_rule[0],
            nutritional_category=best_rule[1],
            confidence=confidence,
            source="ia_regras",
            explanation=f"Correspondência semântica identificada pelos termos: {', '.join(matched_terms)}.",
        )

    if best_rule is not None and best_score > 0:
        return ClassificationResult(
            raw_description=raw_description,
            expanded_text=expanded_text,
            tokens=tokens,
            financial_category=best_rule[0],
            nutritional_category=best_rule[1],
            confidence="estimada",
            source="ia_regras",
            explanation="Correspondência parcial; classificação estimada sujeita à revisão do usuário.",
        )

    llm_result = _try_llm_classification(raw_description, expanded_text)
    if llm_result is not None:
        return ClassificationResult(
            raw_description=raw_description,
            expanded_text=expanded_text,
            tokens=tokens,
            financial_category=llm_result[0],
            nutritional_category=llm_result[1],
            confidence="estimada",
            source="ia_llm",
            explanation="Classificação estimada por modelo generativo externo configurado no backend.",
        )

    return ClassificationResult(
        raw_description=raw_description,
        expanded_text=expanded_text,
        tokens=tokens,
        financial_category="Outros",
        nutritional_category="Outros",
        confidence="desconhecida",
        source="ia_regras",
        explanation="Dados insuficientes no nome do item; marcada como desconhecida para não inventar perfil nutricional.",
    )


def classify_product_text(raw_description: str, db: Session | None = None) -> tuple[str, str, str, str]:
    """Interface enxuta usada durante a ingestão de notas fiscais."""
    res = analyze_product_description(raw_description, db=db)
    return (res.financial_category, res.nutritional_category, res.confidence, res.source)
