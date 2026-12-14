# VietABank Knowledge Management Service (KBM `:8100`)

Independent FastAPI microservice providing multi-document banking knowledge storage (`MinIO`), vector & full-text search (`PostgreSQL 16 + pgvector`), versioned `Alembic` migrations, Atomic Replace (`v1 → v2`), 3-level ACL (`PUBLIC` / `RESTRICTED` / `CONFIDENTIAL`), and 5-step Hybrid RAG retrieval.

## Quickstart

```bash
cd web_app/knowledge_service
cp .env.example .env            # configure GEMINI_API_KEY and credentials
docker compose -f docker-compose.kbm.yml up -d
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt

# Run server (both commands work identically)
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8100
# or: .venv/bin/python main.py
```

## Verification & Migrations

```bash
.venv/bin/python -m alembic -c app/alembic.ini current
.venv/bin/python -m pytest -v
```

## Documentation
- Service docs index: [docs/README.md](docs/README.md)
- Documentation contract: [docs/CONVENTIONS.md](docs/CONVENTIONS.md)
- Agent rules: [AGENTS.md](AGENTS.md)
