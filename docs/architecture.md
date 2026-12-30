# Architecture

```mermaid
flowchart LR
  UI[React RTL UI] --> API[FastAPI]
  API --> Auth[JWT + workspace membership]
  API --> DB[(SQLite / PostgreSQL)]
  API --> Queue[DB-backed run queue]
  Worker[Worker] --> Queue
  Worker --> NLP[Normalization + classifier + extraction]
  Worker --> RAG[Hybrid retrieval]
  RAG --> Chunks[(Document chunks + embeddings)]
  Worker --> Planner[Deterministic planner / validated LLM plan]
  Planner --> Tools[Typed tool registry]
  Tools --> Internal[Tasks, notes, follow-ups]
  Tools --> Approval[Human approval]
  Approval --> Draft[Approved reply draft]
  Worker --> Audit[Audit events]
```

## Boundaries

- `app/services/text.py`: Arabic normalization, tokenization, language detection.
- `app/services/classifier.py`: deterministic category, priority, sentiment, urgency, and entity extraction.
- `app/services/embeddings.py`: embedding provider interface; hashing default, optional sentence-transformers.
- `app/services/documents.py`: heading-aware chunking, metadata, hybrid lexical/vector retrieval, reranking, citations.
- `app/agent/llm.py`: optional OpenAI-compatible structured planning and grounded drafting. Output is schema-validated.
- `app/agent/planner.py`: local safety invariants, automation rules, approval policy, LLM-plan merge.
- `app/agent/tools.py`: typed tool registry and executors.
- `app/agent/executor.py`: run state machine, steps, approvals, retries, audit events.
- `ml/`: external dataset import, cleaning, category mapping, TF-IDF/logistic-regression training.

## Data and tenancy

Every operational record carries `workspace_id`. API dependencies resolve the JWT user and require a membership row for the `X-Workspace-Id` header. Cross-workspace reads return 404 or 403 and are covered by tests.

## Migrations

The demo uses SQLAlchemy `create_all` for zero-setup SQLite/PostgreSQL startup. For a production deployment, introduce Alembic revisions before the first schema change; do not rely on `create_all` to alter existing tables.
