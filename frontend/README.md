# KI-Check frontend

Node.js frontend for uploading documents and showing pipeline results from the FastAPI backend.

## Run

1. Start backend API:

```bash
cd ../backend
uvicorn app.main:app --reload --port 8000
```

2. Start frontend:

```bash
npm start
```

Then open [http://localhost:3000](http://localhost:3000).

## What it does

- uploads files with `slot_class` to backend `/api/upload`
- triggers backend processing via `/api/process/{job_id}`
- reads results via `/api/status/{job_id}`
- renders `doc_class`, `metadata`, `formal_flags`, `rule_compliance`, `issues`, `tips`, and raw JSON

## Example file

## Optional env vars

- `BACKEND_API_BASE` (default: `http://127.0.0.1:8000`)
- `REFERENCE_DATE` (default: `2026-04-16`)
- `BUNDESLAND_HINT` (optional)
- `ALLOW_BACKEND_FALLBACK=true` to return placeholder data if backend is unavailable
