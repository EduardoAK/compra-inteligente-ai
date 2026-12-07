# Decisões Técnicas e Conceitos de Inteligência Artificial — Compra Inteligente AI

Este documento detalha as escolhas arquiteturais, garantias de segurança e os mecanismos de Inteligência Artificial aplicados no projeto.

---

## 1. Decisões Arquiteturais

### Separação SPA (React + TypeScript) + API REST (FastAPI)
- **Por quê:** garante desacoplamento completo entre interface e lógica de dados/IA. O frontend nunca acessa credenciais de IA ou banco de dados diretamente.
- **Contrato tipado:** todos os endpoints do FastAPI usam schemas **Pydantic v2**, validando tipos, intervalos numéricos (preços > 0, limites percentuais) e formatos (`YYYY-MM`, extensão `.xml`) antes de atingir regras de negócio.

### Persistência com SQLAlchemy 2.0 (SQLite → PostgreSQL)
- **Por quê:** o SQLite oferece zero fricção para execução local e testes isolados, mantendo integridade referencial ativada explicitamente (`PRAGMA foreign_keys=ON`).
- **Migração futura:** toda a camada de modelos (`backend/app/models/entities.py`) usa tipos portáveis do SQLAlchemy 2.0, permitindo migrar para PostgreSQL apenas alterando `DATABASE_URL` no `.env`.

### Segurança na Ingestão de NFC-e
1. **Prevenção a SSRF na consulta de QR Code:** o serviço `nfce_service.py` valida se a URL pertence a um domínio oficial `.gov.br` com palavras-chave fiscais (`sefaz`, `fazenda`, `nfce`, `svrs`, etc.) antes de disparar requisições HTTP.
2. **Prevenção a XXE em arquivos XML:** o upload de XML utiliza exclusivamente `defusedxml.ElementTree` com limite máximo de 2 MB e validação de extensão `.xml`.
3. **Respeito a mecanismos anti-bot:** detecção de HTTP 403/429/503 e marcadores `captcha`/`turnstile`/`cloudflare`, acionando fallbacks transparentes sem inventar dados.

---

## 2. Separação Clara: IA Generativa vs. PLN Clássico vs. Regras de Negócio

| Funcionalidade | Abordagem Técnica | Como Funciona |
| :--- | :--- | :--- |
| **Interpretação de nomes abreviados de cupom** | **PLN Clássico (Normalização + Expansão Lexical)** | Remove acentos (`NFKD`), filtra pesos/unidades (`500G`, `2L`, `TP1`) e expande abreviações de varejo (`REFRIG`, `QJO`, `DET`, `BISC`, `CONG`). |
| **Classificação financeira e nutricional** | **Classificador Ponderado por N-gramas + Aprendizado Incremental + LLM Opcional** | Calcula pontuação por correspondência de tokens e bigramas. Correções manuais são gravadas em `product_corrections` e sobrepõem regras futuras (`feedback loop`). LLM só é chamada se configurada no `.env` e quando o item permanece desconhecido. |
| **Pontuação Financeira (0–100)** | **Algoritmo Estatístico + Regras Transparentes** | Soma ponderada: Orçamento (40 pts) + Evolução vs. mês anterior (25 pts) + Distribuição por categoria (20 pts) + Eficiência de preços (15 pts). |
| **Pontuação Nutricional (0–100)** | **Algoritmo Baseado em Grupos Alimentares** | Exclui higiene/limpeza da base e pondera: In natura/proteínas (35 pts) + Moderação de ultraprocessados (25 pts) + Controle de bebidas açucaradas/doces (20 pts) + Variedade (20 pts). |
| **Comparação de preços e tendências** | **Análise Histórica de Séries Temporais** | Agrupa `price_history` por `product_id` para calcular mínimo, máximo, variação percentual e estabelecimento mais econômico. |
| **Narrativa da Análise Inteligente** | **Motor Determinístico + LLM Opcional** | Gera síntese baseada nos números reais do SQLite; opcionalmente enriquece o parágrafo executivo enviando apenas dados agregados anônimos para o LLM configurado no backend. |

---

## 3. Pontos-Chave para Apresentação Técnica

- **Zero alucinação de dados:** quando uma consulta na SEFAZ falha ou um item é genérico demais (`ITEM GENERICO COD 998877`), o sistema assume explicitamente o estado `blocked_or_unavailable` ou `desconhecida` em vez de fabricar preços ou informações nutricionais.
- **Ética em Saúde:** a análise nutricional jamais emite diagnósticos clínicos ou presume condições de saúde individuais, exibindo aviso educativo explícito em API e interface.
- **Qualidade orientada a testes:** durante os testes da Etapa 7 e Etapa 8, a suíte automatizada detectou e corrigiu dois bugs reais: flexão de gênero na expansão de abreviação (`LASANHA CONG` → `congelado` vs `congelada`) e escopo multi-mês na detecção de compras recorrentes.
