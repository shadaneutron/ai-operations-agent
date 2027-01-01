# Deployment

The demo is split into a static frontend and a FastAPI backend so each can be hosted independently.

## Backend

Required environment variables:

```bash
DATABASE_URL=postgresql://user:password@host:5432/wasl_ops
JWT_SECRET=replace-with-at-least-32-random-characters
CORS_ORIGINS=https://your-frontend.example.com
PORT=8000
```

Optional:

```bash
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=
EMBEDDING_PROVIDER=hashing
```

Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Seed the demo workspace (real public-source knowledge base) once:

```bash
python -m app.seed
```

Health check: `GET /health`.

Run the worker as a separate process when queued runs should be processed outside the API:

```bash
python -m app.worker
```

## Frontend

Set the API base URL at build time:

```bash
VITE_API_BASE_URL=https://your-backend.example.com/api
npm ci
npm run build
```

Serve `frontend/dist` as a static site with SPA fallback to `index.html`. The included `frontend/Dockerfile` and `nginx.conf` do this.

## Demo checklist

1. Deploy backend and set `CORS_ORIGINS` to the exact frontend origin.
2. Run `python -m app.seed` against the production database.
3. Build frontend with `VITE_API_BASE_URL` pointing to the backend `/api`.
4. Open the frontend and log in with `demo@wasl.local` / `demo12345`.
5. Submit an Arabic refund request, inspect citations and plan, approve the draft, then check tasks and audit.

Change the demo password or disable the demo account before using the deployment for real data.
