# ContextIQ

ContextIQ is a private knowledge workspace for uploading company documents,
searching their contents, and getting answers linked back to source passages.
This repository contains a runnable local-first MVP with an optional
OpenAI-compatible chat and embedding API.

## Features

- Organization-scoped registration and account management.
- Signed, expiring bearer tokens and salted PBKDF2 password hashes.
- Upload, list, search, and delete PDF, DOCX, TXT, and Markdown documents.
- Text extraction, overlapping passages, keyword retrieval, and optional
  embedding-based hybrid ranking.
- Answers with citations restricted to retrieved source passages. Without an
  LLM configuration, the API returns a deterministic extractive answer.
- SQLite for local use; PostgreSQL with persistent document storage in Compose.
- Alembic migrations, backend integration/evaluation tests, frontend tests,
  GitHub Actions CI across Python 3.12–3.14, and a container-build check.

The project is an MVP, not a fully hardened enterprise deployment. Important
scale and production limitations are listed below.

## Run locally on Windows

Requirements: Python 3.12, 3.13, or 3.14; Node.js 20+; and npm.

From the project root in PowerShell:

```powershell
Copy-Item .env.example .env
py -3 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). API docs are available
at `http://localhost:8000/docs`. Database migrations run automatically when
the API starts. The default development configuration uses the root
`contextiq.db` and `uploads/` directory; both are local data.

Registration is enabled in development by default. Each self-registered user
gets a private organization. To add another user to an existing organization,
use the CLI from the project root after starting the API once:

```powershell
backend\.venv\Scripts\python.exe -m app.cli create-user `
  --email teammate@example.com `
  --name "Team Member" `
  --organization "Acme" `
  --organization-id 1
```

The password is entered interactively and is never passed on the command line.
The CLI prints the new user ID and organization ID.

## Use an AI provider (optional)

The app is fully usable without an AI service. Configure any provider exposing
the OpenAI-compatible endpoints `/chat/completions` and/or `/embeddings` in
`.env`:

```dotenv
LLM_PROVIDER=openai
LLM_API_KEY=your-key
LLM_MODEL=your-chat-model
LLM_API_BASE_URL=https://api.openai.com/v1

EMBEDDING_PROVIDER=openai
EMBEDDING_API_KEY=your-key
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_API_BASE_URL=https://api.openai.com/v1
EMBEDDING_DIMENSIONS=1536
```

Provider names enable the corresponding feature; the configured base URL,
model, and API key determine the request. Embeddings are stored with passages
and combined with keyword scores. If a configured provider is unavailable or
misconfigured, the API returns an error rather than silently pretending to
use it. Keep credentials in `.env` or a managed secret store, never in source
control.

## Run with Docker Compose

Docker Desktop with Compose is required. Copy the example configuration, then
set unique local values for `APP_SECRET_KEY` and `POSTGRES_PASSWORD`. Generate
a signing key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the services:

```powershell
docker compose up --build
```

Open `http://localhost:3000`. The API is also exposed at `http://localhost:8000`.
PostgreSQL and uploaded files persist in named Docker volumes. Compose uses
`APP_ENV=production` and disables public registration; provision users with
the backend CLI, for example:

```powershell
docker compose exec backend python -m app.cli create-user `
  --email owner@example.com `
  --name "Workspace Owner" `
  --organization "Acme"
```

To add another account to that organization, pass the organization ID printed
by the first command with `--organization-id`. Use URL-safe characters in the
local PostgreSQL password because it is included in `DATABASE_URL`.

## API overview

All routes are under `/api/v1`:

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/health/live` | Process liveness |
| `GET` | `/health/ready` | Database readiness |
| `POST` | `/auth/register` | Register a user (disabled when configured off) |
| `POST` | `/auth/login` | Exchange credentials for a bearer token |
| `GET` | `/auth/me` | Read the authenticated account |
| `GET` | `/documents` | List organization documents |
| `POST` | `/documents/upload` | Validate, extract, chunk, and index a document |
| `DELETE` | `/documents/{id}` | Delete an organization document |
| `POST` | `/search` | Retrieve matching source passages |
| `POST` | `/query` | Return an answer and its source citations |

Protected routes require `Authorization: Bearer <access_token>`. Uploads are
limited by `MAX_UPLOAD_SIZE_MB` (25 MB by default). PDF files must contain
extractable text; OCR is not included.

## Checks

From the project root:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests
Set-Location frontend
npm test -- --run
npm run build
```

The backend tests use a temporary SQLite database and remove it after the run.
The RAG evaluation test checks recall@3 against a fixed, synthetic policy
corpus. GitHub Actions tests the backend on Python 3.12–3.14.

## Configuration and security

Copy `.env.example` to `.env`. Development mode uses a development-only token
signing fallback when `APP_SECRET_KEY` is blank; never use that fallback for
deployment. Production mode requires a signing key of at least 32 characters
and `ALLOW_REGISTRATION=false`. A strong, unique key is required per
environment. Bearer tokens expire after eight hours; the browser keeps them
only in memory and requires a new sign-in after a reload.

Every document and passage is filtered by the authenticated user's
organization. Filenames are not used as storage paths. Uploads are size/type
checked, provider keys are not returned to clients, and model-generated
citations are checked against the retrieved source set. Treat uploaded
documents as untrusted input.

## Current MVP limitations

- Retrieval currently loads an organization's passages and scores them in the
  application. JSON embeddings and cosine similarity are suitable for a
  small local corpus, not a large enterprise index. Production scale needs
  indexed full-text search and pgvector (or a managed vector service).
- There is no OCR, asynchronous ingestion queue, document versioning,
  workspace-level access control, user invitation flow, password reset, or
  conversation history.
- The Compose configuration is for local evaluation, not a hardened public
  deployment. Production still needs TLS and proxy hardening, rate limiting,
  managed secrets, backup/restore procedures, retention controls, monitoring,
  and a security review of the target environment.
- Provider access is optional and costs/limits depend on the configured
  service. External provider calls transmit the question and retrieved
  passages to that provider.
