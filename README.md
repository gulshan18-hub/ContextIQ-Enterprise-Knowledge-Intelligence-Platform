# ContextIQ

ContextIQ is an enterprise knowledge platform for searching authorized company
documents and answering questions with verifiable citations. This repository is
being implemented in stages; the current version is **Stage 2: database and
identity foundations**. The project now includes a working FastAPI backend,
SQLite-backed local persistence for development, and an auth scaffold for
registration, login, and the authenticated user endpoint.

## Architecture overview

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, and TanStack
  Query. It communicates with the versioned FastAPI API through Vite's `/api`
  development proxy.
- **Backend:** Python 3.12, FastAPI, Pydantic Settings, and SQLAlchemy 2.x.
  Routes are versioned under `/api/v1`; persistence and migrations are
  introduced in the database stage.
- **Data and retrieval:** PostgreSQL with pgvector and PostgreSQL full-text
  search; ingestion, embeddings, hybrid retrieval, and grounded generation are
  separate backend services.
- **Deployment:** Docker Compose will run the web app, API, and PostgreSQL.
  Production uploads must use persistent, access-controlled storage rather than
  an ephemeral container filesystem.

## Dependency plan

| Area | Planned dependencies | Stage |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Vitest, React Testing Library | 1, then frontend integration |
| API/configuration | FastAPI, Uvicorn, Pydantic Settings | 1 |
| Persistence | SQLAlchemy 2.x, Psycopg, Alembic, pgvector | 2 |
| Authentication and validation | Password hashing, signed/session-based authentication, authorization helpers, request rate limiting | 3 |
| Ingestion and RAG | PyMuPDF, python-docx, embedding/LLM provider adapters, optional reranker | 4–6 |
| Evaluation and operations | Pytest, evaluation metrics, Docker, Compose, GitHub Actions | 8–10 |

Dependencies are added when their stage is implemented; no provider credentials
or production secrets belong in the repository.

## Phased implementation checklist

- [x] 1. Project scaffolding and configuration
- [x] 2. PostgreSQL-oriented persistence foundation with local SQLite fallback
- [x] 3. Authentication and authorization scaffold (register/login/me)
- [ ] 4. Document ingestion and processing
- [ ] 5. Embeddings and hybrid retrieval
- [ ] 6. Grounded generation and citations
- [x] 7. React frontend integration
- [ ] 8. RAG evaluation suite
- [ ] 9. Security and integration tests
- [ ] 10. Docker, CI/CD, and deployment documentation

## Security decisions

- Registration will be disabled by default; organization administrators will
  provision users unless a later product decision enables controlled
  registration.
- All tenant-owned records and retrieval operations will be scoped to the
  authenticated organization. Workspace and document permissions will be
  enforced by the API before search results can enter an LLM prompt.
- Uploads will use generated storage identifiers, strict type/size checks, and
  persistent storage. User-provided filenames will never become filesystem
  paths.
- Passwords will be stored only as secure hashes. Browser authentication will
  avoid long-lived credentials in localStorage; session/token handling will be
  finalized with the authentication implementation.
- Document passages and model output are untrusted. The backend will validate
  citation IDs against retrieved authorized evidence and refuse unsupported
  questions. Prompt instructions alone cannot eliminate prompt-injection risk.
- Secrets are supplied through environment configuration. Production
  deployments must use managed secrets, TLS, least-privilege database roles,
  backups, and restricted CORS origins.

## Current scaffold

The initial API exposes `GET /api/v1/health/live`. It is a liveness check only:
it does not claim that PostgreSQL or external AI providers are ready. The
frontend calls that endpoint and displays the actual API connection state; it
does not show demo statistics or simulated product data.

### Requirements

- Python 3.12
- Node.js 20 or newer with npm
- PostgreSQL with pgvector will be needed from Stage 2 onward

### Run on Windows (PowerShell)

From the repository root:

```powershell
Copy-Item .env.example .env
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e "backend[dev]"
python -m uvicorn app.main:app --app-dir backend --reload
```

In a second PowerShell terminal, from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`). The API's
interactive documentation is at `http://localhost:8000/docs`.

If PowerShell blocks virtual-environment activation, use the environment's
interpreter directly instead:

```powershell
backend\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

### Checks

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests
cd frontend
npm test -- --run
npm run build
```

## Configuration

Copy `.env.example` to `.env`. Settings are validated by the API on startup.
`APP_SECRET_KEY` and AI credentials are intentionally not required by this
scaffold; authentication and provider-dependent features will fail closed or
remain unavailable until their stages are implemented and configured. Never
commit `.env`.

## Deployment and limitations

There is not yet a Docker deployment, database schema, authentication flow,
document processing worker, search endpoint, or answer-generation endpoint.
These are planned stages, not implemented features. Before production use,
complete the remaining stages, configure TLS and managed secrets, provision
pgvector and persistent file storage, set backups and retention policies, and
review the security assumptions for the deployment environment.

