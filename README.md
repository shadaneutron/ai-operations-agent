# Wasl Ops — AI Operations Agent for Telecom Support

Bilingual Arabic/English operations console: incoming telecom support requests are classified, entities are extracted, real policy documents are retrieved with citations, an execution plan is created, safe internal tools run automatically, and external replies wait for human approval. Every step is stored in a run timeline and audit log. Full Arabic RTL / English LTR interface toggle, persisted in the browser.

> **Unofficial portfolio demo.** The knowledge base is ingested from **public Vodafone Egypt pages** (web.vodafone.com.eg) with source URLs, fetch dates, and content hashes. This project is **not affiliated with Vodafone**, does not connect to any live Vodafone system, and cannot see or change real customer accounts. Approved replies are *ready to send* — nothing is auto-sent.

![Inbox (Arabic)](docs/screenshots-v2/02-inbox-ar.png)
![Request detail with agent run (Arabic)](docs/screenshots-v2/03-request-detail-ar.png)
![Knowledge base with real sources](docs/screenshots-v2/06-knowledge-ar.png)

## What is real here

- **Real knowledge base**: 12 public Vodafone Egypt policy/support pages (e-shop terms & returns, website terms, Vodafone Cash + transfer fees, Home DSL, service center, Flex bundles, roaming, contact channels, Amazon/Google subscription terms), fetched 2027-01-01, extracted to text, chunked (219 chunks) and indexed. Full list: [docs/knowledge-sources.md](docs/knowledge-sources.md). Refresh any time:
  ```bash
  cd backend && python -m app.ingest_vodafone          # re-fetch public pages (robots-aware)
  cd backend && python -m app.ingest_vodafone --check  # validate the committed snapshot
  ```
  The snapshot (`backend/data/vodafone_sources.json`) is committed, so seeding works offline. Citations in the UI link back to the original Vodafone page.
- **Real database**: PostgreSQL via Docker Compose is the documented full-stack default; SQLite is the light local-dev fallback. Users, workspaces, requests, agent runs/steps, approvals, tasks, follow-ups, customer notes, documents/chunks, automation rules, and audit events are all DB tables — no in-memory or static data. Schema is created with SQLAlchemy `create_all` (see Limitations).
- **Real login**: registration + login pages, passwords verified against salted hashes in the DB, JWT sessions, protected UI (unauthenticated users are sent to login), logout, and workspace-scoped isolation (a token cannot read another workspace). A newly registered user gets their own workspace pre-provisioned with the knowledge base and default automation rules.
- **Real flow**: submit an Arabic/English telecom request → classification + entity extraction → hybrid RAG over the ingested policies with cited excerpts and source links → planner actions → internal tools create real task/note/follow-up records → reply draft grounded in a quoted policy excerpt → human approval gate → audit log.

Demo account after seeding: `demo@wasl.local / demo12345` (clearly-labelled demo user; the three seeded inbox requests are labelled samples, everything the agent answers comes from the real documents).

## Where the AI is

| Layer | Implementation |
| --- | --- |
| Interface | Bilingual Arabic/English UI, RTL/LTR switching, persisted language |
| Arabic NLP | Normalization of diacritics/tatweel/alef/ya/ta-marbuta, light definite-article stripping, tokenization, language detection |
| Classification | Deterministic Arabic/English telecom categories (e-shop orders, Vodafone Cash, home internet, bundles, network, account services, billing, technical, complaint…), sentiment, priority, urgency, confidence, matched terms |
| Entity extraction | Email, phone, order/invoice reference, relative and ISO deadlines |
| External ML training | TF-IDF + logistic regression trained on the Kaggle multilingual support-ticket dataset |
| Ingestion | Robots-aware fetcher for public pages; heading-aware chunking with overlap, offsets, token counts, source URL + fetched date + SHA-256 per document |
| Embeddings | Zero-download hashing embeddings by default; optional multilingual sentence-transformers provider |
| Retrieval | Hybrid vector cosine + BM25-style lexical scoring, per-query normalization, title/heading and category-source rerank boosts, cited chunks with score breakdown |
| Planner | Deterministic planner by default; optional OpenAI-compatible structured-output planner |
| Tool safety | Typed tool registry, Pydantic payload validation, unknown/duplicate/invalid LLM tool calls rejected |
| Drafting | Grounded reply draft quoting the retrieved policy excerpt with its source link; LLM when configured, local template otherwise |
| Automation | Category/keyword rules that raise priority or force approval |
| Observability | Run steps, decision summaries, provider name, attempts, approvals, audit events |

The UI shows concise decision summaries and structured inputs/outputs. It does not expose chain-of-thought.

## External data and evaluation

External classifier training uses Tobias Bueck's **Multilingual Customer Support Tickets** dataset from Kaggle under CC BY 4.0. Raw data is not committed. See [docs/data-card.md](docs/data-card.md).

Held-out run on the downloaded 28,587-row English/German file:

- Train/test: 22,869 / 5,718 stratified split
- TF-IDF + logistic regression accuracy: **0.7503**, macro F1: **0.6410**

That dataset has no Arabic, so Arabic is evaluated separately on a small curated Egyptian set (regression set, not an external benchmark):

- Curated Arabic/Egyptian classification: **0.944 accuracy, 0.956 macro F1** on 18 examples (incl. telecom categories)
- Curated mixed Arabic/English classification: **0.900 accuracy, 0.902 macro F1** on 30 examples
- Retrieval over the real ingested Vodafone corpus: **Recall@3 1.000, MRR 0.883** on 10 queries

Reproduce: `cd backend && python -m evaluation.run_evaluation`

## Run locally

### Option A — Docker Compose (PostgreSQL, recommended full stack)

```bash
docker compose up --build
docker compose exec backend python -m app.seed
```

Open http://localhost:5173 and log in with the demo account, or register your own user — your workspace is provisioned with the knowledge base automatically.

### Option B — Light local dev (SQLite fallback)

Backend (terminal 1):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Worker (terminal 2, same venv): `python -m app.worker`

Frontend (terminal 3):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. If port 8000 is blocked on your machine, run the backend on 8010 and point the frontend at it: create `frontend/.env` with `VITE_API_BASE_URL=http://127.0.0.1:8010/api`, then `npm run dev`.

## API overview

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `POST/GET /api/requests`, `GET /api/requests/{id}`
- `POST /api/requests/{id}/runs`, `GET /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/process`
- `GET /api/approvals`, `POST /api/approvals/{id}/approve|reject`
- `GET/POST/PATCH /api/tasks`
- `GET/POST /api/documents`, `GET /api/documents/search?q=...`
- `GET/POST/PATCH/DELETE /api/rules`
- `GET /api/metrics`, `GET /api/audit-events`, `GET /health`

Workspace-scoped endpoints require `Authorization: Bearer <token>` and `X-Workspace-Id: <workspace-id>`.

## Configuration

Backend variables are documented in `backend/.env.example`. The demo runs without paid keys:

- `DATABASE_URL`: PostgreSQL in Docker Compose; defaults to local SQLite for light dev.
- `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`: optional OpenAI-compatible provider.
- `EMBEDDING_PROVIDER=hashing`: default zero-download embeddings; `sentence-transformers` after installing `backend/requirements-embeddings.txt`.
- `CORS_ORIGINS`: exact frontend origins.

Frontend uses `VITE_API_BASE_URL`, for example `https://api.example.com/api`. Deployment guide: [docs/deployment.md](docs/deployment.md).

## Tests and quality

```bash
cd backend
ruff check app ml evaluation tests
pytest -q
python -m evaluation.run_evaluation

cd ../frontend
npm run typecheck
npm run build
```

Tests cover auth/workspace isolation, registration provisioning, Arabic normalization, entity/urgency extraction, chunking, hybrid retrieval ranking, agent run + approval flow, automation-rule approval policy, external dataset import/category mapping, and invalid LLM plan rejection.

## Design decisions

- **Real sources, cited**: policy answers quote ingested public pages and link to them; the snapshot carries fetch dates and hashes so staleness is visible.
- **Deterministic fallback first:** the demo works offline and every action remains explainable.
- **LLM output is untrusted:** structured plans are validated against tool schemas and local policy before execution.
- **External actions need people:** reply drafts always require approval; approval means ready to send, not fake delivery.
- **Light default install:** hashing embeddings avoid a large model download; transformer embeddings are optional.

## Limitations

- Unofficial demo: public pages change, so the snapshot can go stale — re-run the ingestion script to refresh. No live Vodafone account, order, billing, or network integration exists; the agent cannot check a real customer's status.
- The e-shop terms page serves its body in English even on the Arabic URL; Arabic queries reach it through synonym expansion and category-source reranking, not translation.
- Hashing embeddings are a lexical-semantic baseline, not transformer-level paraphrase understanding.
- The deterministic classifier is transparent and testable, but will miss ambiguous phrasing. The external ML model was trained on English/German tickets and is not an Arabic model; the curated Arabic set is small.
- Document ingestion accepts pasted text for user documents, not PDF/Word/OCR yet.
- Approved replies are ready-to-send records; no email/calendar/CRM delivery integration.
- Demo schema creation uses SQLAlchemy `create_all`; production schema evolution should use Alembic migrations. Upgrading an existing v1 SQLite file in place is not supported — delete the old `.db` and re-seed.
- No public deployment is connected; run it locally or via Docker Compose.

## Roadmap

- PDF/Word ingestion with page-level citations
- Arabic labeled dataset expansion and classifier calibration
- Email and calendar integrations behind the existing approval policy
- Per-workspace model/provider settings and cost tracking
- Alembic migrations and role-based approval permissions

## Author

Built by **Shada Khaled** as a portfolio project in Arabic NLP, AI agents, automation, and full-stack development.
