# Wasl Ops — AI Operations Agent

Bilingual Arabic/English AI operations agent for a small business, with a full interface language toggle (Arabic RTL / English LTR, persisted in the browser). Incoming requests are classified, entities and deadlines are extracted, company documents are retrieved with citations, an execution plan is created, safe internal tools run automatically, and external replies wait for human approval. Every step is stored in a run timeline and audit log.

The seeded company, **Noor Digital Studio**, is fictional and was created for this portfolio demo. Its policies are demo documents, not real company data. Each workspace can paste its own documents into the RAG index.

## Demo flow

1. Log in with the seeded demo account.
2. Submit an Arabic request, for example a refund request with an invoice number.
3. Inspect classification confidence, urgency, extracted entities, retrieved policy chunks, and planner actions.
4. Approve or reject the drafted reply.
5. Check the created task, follow-up, customer note, and audit events.

Demo credentials after seeding:

```text
demo@wasl.local / demo12345
```

## Where the AI is

| Layer | Implementation |
| --- | --- |
| Interface | Bilingual Arabic/English UI with RTL/LTR layout switching and persisted language preference |
| Arabic NLP | Normalization of diacritics/tatweel/alef/ya/ta-marbuta, light definite-article stripping, tokenization, language detection |
| Classification | Deterministic Arabic/English category, sentiment, priority, urgency score, confidence, matched terms |
| Entity extraction | Email, phone, order/invoice reference, relative and ISO deadlines |
| External ML training | TF-IDF + logistic regression trained on the Kaggle multilingual support-ticket dataset |
| RAG ingestion | Heading-aware chunking with overlap, offsets, token counts, source/title metadata |
| Embeddings | Zero-download hashing embeddings by default; optional multilingual sentence-transformers provider |
| Retrieval | Hybrid vector cosine + BM25-style lexical scoring, per-query normalization, exact-phrase rerank boost, cited chunks with score breakdown |
| Planner | Deterministic planner by default; optional OpenAI-compatible structured-output planner |
| Tool safety | Typed tool registry, Pydantic payload validation, unknown/duplicate/invalid LLM tool calls rejected |
| Drafting | Grounded reply draft from retrieved citations; LLM when configured, local template otherwise |
| Automation | Category/keyword rules that raise priority or force approval |
| Observability | Run steps, decision summaries, provider name, attempts, approvals, audit events |

The UI shows concise decision summaries and structured inputs/outputs. It does not expose chain-of-thought.

## External data and evaluation

External classifier training uses Tobias Bueck's **Multilingual Customer Support Tickets** dataset from Kaggle under CC BY 4.0. Raw data is not committed. See [docs/data-card.md](docs/data-card.md) for attribution, cleaning, category mapping, and limitations.

Actual held-out run on the downloaded 28,587-row English/German file:

- Train/test: 22,869 / 5,718 stratified split
- TF-IDF + logistic regression accuracy: **0.7503**
- Macro F1: **0.6410**

That dataset has no Arabic, so Arabic is evaluated separately on a small curated Egyptian set. It is a regression set, not an external benchmark:

- Curated Arabic/Egyptian classification: **0.917 accuracy, 0.911 macro F1** on 12 examples
- Curated mixed Arabic/English classification: **0.900 accuracy, 0.902 macro F1** on 30 examples
- Fictional-policy retrieval: **Recall@3 1.000, MRR 0.950** on 10 queries

Reproduce evaluation:

```bash
cd backend
python -m evaluation.run_evaluation
```

Train the external classifier:

```bash
cd backend
pip install -r requirements-ml.txt
python -m ml.download_dataset
python -m ml.train_classifier --csv data/raw/aa_dataset-tickets-multi-lang-5-2-50-version.csv
```

## Architecture

```mermaid
flowchart LR
  UI[React AR/EN RTL-LTR UI] --> API[FastAPI]
  API --> DB[(SQLite / PostgreSQL)]
  API --> Queue[DB-backed runs]
  Worker[Worker] --> NLP[NLP + extraction]
  Worker --> RAG[Hybrid RAG]
  Worker --> Planner[Planner]
  Planner --> Tools[Typed tools]
  Tools --> Approval[Human approval]
  Worker --> Audit[Audit log]
```

More detail: [docs/architecture.md](docs/architecture.md) and [docs/agent-workflow.md](docs/agent-workflow.md).

## Run locally

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173 and log in with the demo account.

Worker, in a separate terminal:

```bash
cd backend
source .venv/bin/activate
python -m app.worker
```

Docker Compose:

```bash
docker compose up --build
docker compose exec backend python -m app.seed
```

Then open http://localhost:5173.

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

- `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`: optional OpenAI-compatible provider.
- `EMBEDDING_PROVIDER=hashing`: default zero-download embeddings.
- `EMBEDDING_PROVIDER=sentence-transformers`: optional transformer embeddings after installing `backend/requirements-embeddings.txt`.
- `DATABASE_URL`: SQLite by default, PostgreSQL in Docker/production.
- `CORS_ORIGINS`: exact frontend origins.

Frontend uses `VITE_API_BASE_URL`, for example `https://api.example.com/api`.

Deployment guide: [docs/deployment.md](docs/deployment.md).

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

Tests cover auth/workspace isolation, Arabic normalization, entity/urgency extraction, chunking, hybrid retrieval ranking, agent run + approval flow, automation-rule approval policy, external dataset import/category mapping, and invalid LLM plan rejection.

## Design decisions

- **Deterministic fallback first:** the demo works offline and every action remains explainable.
- **LLM output is untrusted:** structured plans are validated against tool schemas and local policy before execution.
- **External actions need people:** reply drafts always require approval; approval means ready to send, not fake email delivery.
- **Citations over assertions:** retrieved chunks carry document/chunk IDs and vector/lexical scores.
- **Light default install:** hashing embeddings avoid a large model download; transformer embeddings are optional.
- **Fictional RAG corpus:** external tickets train the classifier, but a coherent company knowledge base must come from the workspace itself.

## Limitations

- Hashing embeddings are a lexical-semantic baseline. They handle shared terms and some Arabic morphology, but they do not understand paraphrases like multilingual transformer embeddings.
- The deterministic classifier is transparent and testable, but it will miss ambiguous or unseen phrasing. The external ML model is trained on English/German tickets and is not an Arabic model.
- Curated Arabic evaluation is small; it should be expanded with consented, labeled Egyptian support messages before production claims.
- Document ingestion currently accepts pasted text, not PDF/Word parsing or OCR.
- Email/calendar/CRM integrations are represented as internal tools and approval-gated drafts, not live third-party delivery.
- Demo schema creation uses SQLAlchemy `create_all`; production schema evolution should use Alembic migrations.

## Roadmap

- PDF/Word ingestion with page-level citations
- Arabic labeled dataset expansion and classifier calibration
- Email and calendar integrations behind the existing approval policy
- Per-workspace model/provider settings and cost tracking
- Alembic migrations and role-based approval permissions

## Author

Built by **Shada Khaled** as a portfolio project in Arabic NLP, AI agents, automation, and full-stack development.
