# Compra Inteligente AI

Plataforma Full Stack inteligente para controle de compras de supermercado via leitura de QR Code de NFC-e, categorização automática de produtos por Inteligência Artificial, gestão financeira em Reais (R$) e análise da qualidade nutricional das compras.

### Demonstração Online (Produção)
- **Aplicação Web (Netlify):** https://compra-inteligente-ai.netlify.app
- **Documentação Interativa da API (Swagger / Render):** https://compra-inteligente-ai.onrender.com/docs
- **Banco em Produção:** PostgreSQL (Supabase)

---

## 1. Objetivo e Problema Resolvido

Consumidores recebem cupons fiscais eletrônicos (NFC-e) com descrições abreviadas (como `REFRIG COCA COLA PET 2L` ou `PEITO FRANGO RESF KG`) e raramente acompanham para onde vai o dinheiro do supermercado ou o equilíbrio alimentar do carrinho.

O **Compra Inteligente AI** resolve esse problema ao:
1. Capturar compras via QR Code da NFC-e (câmera/imagem/link), XML oficial, entrada manual ou nota de demonstração.
2. Interpretar e classificar automaticamente os itens em **9 categorias financeiras** e **9 categorias nutricionais** usando PLN.
3. Calcular gastos diários, semanais, mensais, variações de preços entre mercados e alertas de orçamento.
4. Gerar pontuações transparentes (0–100) e recomendações personalizadas financeiras e nutricionais na página **Análise Inteligente**.

---

## 2. Tecnologias Utilizadas

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, React Router, Recharts (gráficos interativos), Lucide React (ícones) e `html5-qrcode` (câmera e leitura de imagem de QR Code).
- **Backend:** Python 3.12+, FastAPI, Pydantic v2 / Pydantic Settings, SQLAlchemy 2.0, `httpx`, `beautifulsoup4`, `lxml` e `defusedxml` (parse seguro de XML contra XXE).
- **Banco de Dados:** SQLite inicialmente (`compra_inteligente.db`), com modelagem pronta para migração para PostgreSQL via variável `DATABASE_URL`.
- **Testes:** `pytest` (backend) e `vitest` + `@testing-library/react` (frontend).
- **Versionamento:** Git com commits semânticos.

---

## 3. Arquitetura do Sistema

```text
Frontend (React + TypeScript + Tailwind + Recharts + html5-qrcode)
   │  HTTP/JSON REST (VITE_API_URL)
   ▼
Backend (FastAPI + Pydantic)
   ├── routers/      (invoices, products, finance, nutrition, analytics, system)
   ├── services/
   │    ├── nfce_service.py      (QR Code, consulta pública SEFAZ, XML defusedxml, manual, demo)
   │    ├── ai_classifier.py     (PLN + abreviações + memória de correções + LLM opcional)
   │    ├── finance_engine.py    (totais, orçamento, alertas, comparador de preços)
   │    ├── nutrition_engine.py  (grupos alimentares, substituições, score 0–100 não clínico)
   │    └── insights_service.py  (score financeiro 0–100, tendências e Análise Inteligente)
   └── models/       (11 tabelas SQLAlchemy 2.0)
   │
   ▼
SQLite (local) / PostgreSQL (produção via DATABASE_URL)
```

Para detalhes profundos das decisões arquiteturais e algoritmos de IA, consulte [docs/ARQUITETURA_E_IA.md](docs/ARQUITETURA_E_IA.md).

---

## 4. Funcionalidades Principais

- **Leitura de QR Code e Ingestão de NFC-e:** câmera ao vivo (`html5-qrcode`), upload de imagem com QR Code, link manual, upload de XML oficial (`.xml`), cadastro manual de itens e 3 notas de demonstração (`equilibrada`, `ultraprocessados`, `completa_mensal`). Transparência total com badge de origem: `SEFAZ_REAL`, `XML_IMPORTADO`, `MANUAL` ou `DEMO_SIMULADA`.
- **Categorização Inteligente (PLN):** expansão de abreviações de supermercado, classificação nas 9 categorias financeiras e 9 nutricionais, nível de confiança (`alta`, `media`, `estimada`, `desconhecida`) e **correção manual com aprendizado persistente**.
- **Controle Financeiro:** gastos do dia, semana e mês, ticket médio, comparação mês a mês, orçamento mensal editável com alertas (`ok`, `alerta`, `excedido`), produtos/categorias/estabelecimentos principais e comparador de preços entre compras.
- **Análise Nutricional:** pontuação 0–100 auditável, identificação de excesso de ultraprocessados, bebidas açucaradas, variedade de frutas/verduras, presença de proteínas e sugestões de substituições equilibradas (**sem diagnóstico médico ou avaliação clínica**).
- **Análise Inteligente AI:** relatório consolidado com scores, problemas identificados, pontos positivos, tendências por categoria, compras recorrentes, recomendações e histórico salvo.

---

## 5. Estrutura das Pastas

```text
compra-inteligente-ai/
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   └── ARQUITETURA_E_IA.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          (config.py, database.py, seed.py)
│   │   ├── models/        (entities.py)
│   │   ├── schemas/       (system.py, invoices.py, products.py, finance.py, nutrition.py, analytics.py)
│   │   ├── services/      (nfce_service.py, ai_classifier.py, finance_engine.py, nutrition_engine.py, insights_service.py)
│   │   ├── routers/       (system.py, invoices.py, products.py, finance.py, nutrition.py, analytics.py)
│   │   └── data/          (demo_nfce.xml)
│   └── tests/             (suíte pytest completa)
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── api/client.ts
        ├── components/    (Layout.tsx, ScoreRing.tsx, SourceBadge.tsx)
        ├── pages/         (8 páginas: Dashboard, Escanear, Histórico, Produtos, Financeiro, Nutricional, Análise IA, Configurações)
        ├── types/api.ts
        └── tests/         (app.test.tsx)
```

---

## 6. Como Instalar e Configurar

### Pré-requisitos
- **Git**
- **Python 3.12+**
- **Node.js 20+** e **npm**

### 1. Clonar o Repositório
```bash
git clone https://github.com/EduardoAK/compra-inteligente-ai.git
cd compra-inteligente-ai
```

### 2. Variáveis de Ambiente
Copie o arquivo de exemplo na raiz do projeto:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```
**Linux / macOS:**
```bash
cp .env.example .env
```

Principais variáveis em `.env`:
- `DATABASE_URL`: padrão `sqlite:///./compra_inteligente.db` (ou string PostgreSQL em produção).
- `AI_PROVIDER`: `none` (padrão local), `gemini` ou `openai_compatible`.
- `AI_API_KEY`: chave opcional **somente no backend** (nunca exponha no frontend nem no Git).
- `VITE_API_URL`: URL da API consumida pelo frontend (`http://127.0.0.1:8000/api/v1`).

### 3. Instalação do Backend

**Windows (PowerShell):**
```powershell
cd backend
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
```
**Linux / macOS:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Instalação do Frontend

```bash
cd frontend
npm install
```

---

## 7. Como Executar Localmente

### 1. Iniciar o Backend (porta 8000)

**Windows (PowerShell):**
```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
**Linux / macOS:**
```bash
cd backend
./venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Documentação interativa da API disponível em: `http://127.0.0.1:8000/docs`

### 2. Iniciar o Frontend (porta 5173)
Em outro terminal:
```bash
cd frontend
npm run dev
```
Acesse no navegador: `http://localhost:5173`

---

## 8. Como Utilizar a Leitura de QR Code

1. Clique em **ESCANEAR NOTA FISCAL** no Dashboard ou no menu lateral.
2. Na aba **Câmera QR Code**, clique em **Iniciar Câmera** (ou use **Ler QR Code de Imagem** para enviar uma foto do cupom).
3. Ao ler um QR Code oficial da SEFAZ (`.gov.br`), o backend valida a URL, extrai a chave de 44 dígitos, UF e CNPJ e tenta consultar a página pública da nota.
4. Caso o portal estadual bloqueie automação (CAPTCHA/Cloudflare) ou tenha layout distinto, o sistema exibe orientação clara sem inventar dados e oferece as abas **Link Manual**, **Importar XML** (você pode testar com `backend/app/data/demo_nfce.xml`), **Entrada Manual** ou **Nota Demonstração**.

---

## 9. Como Funciona a Inteligência Artificial

- **PLN Local (sempre ativo):** normaliza texto, remove acentos/unidades (`500G`, `2L`) e expande abreviações de cupom fiscal (ex.: `REFRIG` → `refrigerante`, `QJO MUSS` → `queijo mussarela`), aplicando matching ponderado por n-gramas.
- **Aprendizado Incremental:** toda correção manual feita em *Produtos e Categorias* é gravada na tabela `product_corrections` e reaplicada automaticamente nas próximas notas fiscais.
- **Algoritmos Transparentes (0–100):** pontuação financeira (orçamento, evolução mensal, distribuição e variação de preços) e nutricional (base in natura/proteínas, ultraprocessados, bebidas açucaradas/doces e variedade).
- **IA Generativa Opcional:** quando `AI_PROVIDER` e `AI_API_KEY` estão configurados no `.env` do backend, apenas itens desconhecidos ou resumos agregados anônimos utilizam o modelo externo.

---

## 10. Como Executar os Testes

### Testes do Backend (`pytest`)
**Windows (PowerShell):**
```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```
**Linux / macOS:**
```bash
cd backend
./venv/bin/pytest -v
```

### Testes e Build do Frontend (`Vitest` + `TypeScript`)
```powershell
cd frontend
npm test
npm run build
```

---

## 11. Limitações Conhecidas

- **Portais estaduais da SEFAZ:** cada UF possui layout HTML próprio e diversos estados adotam CAPTCHA/Turnstile/Cloudflare. Respeitando os limites do serviço, o sistema não tenta burlar proteções anti-bot; nesses casos, orienta a importação do XML autorizado ou cadastro manual.
- **Acesso à câmera no navegador:** navegadores modernos exigem contexto seguro (`http://localhost` ou `https://`) para liberar a webcam/câmera.
- **Classificação nutricional sem tabela nutricional oficial:** como cupons fiscais trazem apenas a descrição comercial resumida do produto (sem rótulo nutricional em gramas de sódio/açúcar), itens ambíguos são marcados como `estimada` ou `desconhecida`. A pontuação nutricional é educativa e não substitui avaliação clínica individual.

---

## 12. Deploy em Produção (Netlify + Render / Railway)

O **Netlify** hospeda o frontend React com HTTPS gratuito (essencial para liberar a câmera do QR Code em celulares), enquanto o backend Python/FastAPI e o banco PostgreSQL rodam em **Render** ou **Railway**:

1. **Backend + PostgreSQL (Render ou Railway):**
   - No Render, você pode usar o arquivo `render.yaml` incluído na raiz (ou criar um *Web Service* com `Root Directory = backend`, *Build* `pip install -r requirements.txt` e *Start* `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - Conecte um banco **PostgreSQL** e defina `DATABASE_URL` (o sistema converte automaticamente `postgres://` ou `postgresql://` para `postgresql+psycopg://`).
2. **Frontend (Netlify):**
   - Conecte o repositório no Netlify — o arquivo `netlify.toml` na raiz já define `base = "frontend"`, `command = "npm run build"`, `publish = "dist"` e redirecionamento SPA (`/* -> /index.html`).
   - Em **Environment variables** do Netlify, adicione `VITE_API_URL=https://sua-api.onrender.com/api/v1`.
3. **CORS no Backend:**
   - Adicione a URL gerada pelo Netlify em `CORS_ORIGINS` no painel do backend (ex.: `https://compra-inteligente-ai.netlify.app`).
