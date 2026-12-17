# Rady — GenAI Technical Support Platform

A portfolio-grade support ticket service built with FastAPI, PostgreSQL, Streamlit, an optional OpenAI provider, Docker Compose and GitHub Actions. This repo is **not yet deployed**. It deliberately fails closed on LLM provider errors, and local retrieval mode is clearly labelled rather than presented as generated AI.

## Architecture

```mermaid
flowchart LR
  Browser --> Streamlit
  Streamlit -->|Bearer-authenticated REST| FastAPI
  FastAPI --> PostgreSQL
  FastAPI -->|Optional configured provider| OpenAI
  FastAPI -->|Official documentation references| KB[Knowledge retrieval]
```

The KB ships four curated public official documentation references (Python, Docker, PostgreSQL, GitHub Actions). Retrieval uses lightweight lexical matching; it is not a vector database or comprehensive RAG ingestion pipeline. No Chroma service is included because a small curated set does not justify a vector database. Add documents from licensed/public sources before expanding the index.

## Run on Windows 11 (PowerShell)

Prerequisites: 64-bit Windows 11, Docker Desktop (WSL 2 backend enabled), WSL 2 installed and running, virtualization enabled in firmware, Git, and at least 4 GB available memory. Start Docker Desktop and wait for its engine to be ready. Verify:

```powershell
docker --version
docker compose version
docker info
```

Clone/open this repository in PowerShell, then create configuration (replace both secrets with long random values):

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `POSTGRES_PASSWORD` and `SECRET_KEY` to unique local secrets. To enable the real hosted LLM integration, set `OPENAI_API_KEY`; without it the interface explicitly returns official-documentation references in `local-retrieval` mode.

Build both images and start all services:

```powershell
docker compose build --no-cache
docker compose up -d
```

Verify service status, health and connectivity:

```powershell
docker compose ps
docker compose logs --tail=100 api frontend db
Invoke-RestMethod http://localhost:8000/health/live
Invoke-RestMethod http://localhost:8000/health/ready
Invoke-WebRequest http://localhost:8501
```

Open Streamlit at <http://localhost:8501> and API docs at <http://localhost:8000/docs>. Register an account in the frontend, create a ticket, review My Tickets, and try the AI Support Assistant. Alternatively create a ticket through the API after signing in:

```powershell
$register = @{email='you@example.com'; name='Demo User'; password='replace-with-a-long-password'} | ConvertTo-Json
Invoke-RestMethod -Method Post http://localhost:8000/auth/register -ContentType 'application/json' -Body $register
$login = Invoke-RestMethod -Method Post http://localhost:8000/auth/login -ContentType 'application/json' -Body (@{email='you@example.com';password='replace-with-a-long-password'} | ConvertTo-Json)
$headers = @{Authorization="Bearer $($login.access_token)"}
$ticket = @{title='Database connection fails'; description='The service cannot reconnect to PostgreSQL after a container restart.';category='database';priority='high'} | ConvertTo-Json
Invoke-RestMethod -Method Post http://localhost:8000/tickets -Headers $headers -ContentType 'application/json' -Body $ticket
Invoke-RestMethod -Method Post http://localhost:8000/assistant -Headers $headers -ContentType 'application/json' -Body (@{question='How do I make Docker database data persistent?'} | ConvertTo-Json)
```

Persistence check: create a ticket, restart application containers, then query your tickets again in Streamlit. PostgreSQL data is held in the named `postgres_data` volume and survives container recreation:

```powershell
docker compose restart api frontend
# Sign in again at http://localhost:8501 and verify the ticket remains.
# Destructive cleanup (deletes database data):
docker compose down -v
```

Run automated tests locally (requires Python 3.12+; test suite uses isolated SQLite):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
ruff check app tests frontend
pytest -q --cov=app --cov-report=term-missing
bandit -q -r app
```

Check GitHub Actions execution: push a feature branch and open a PR targeting `main`; inspect the repository **Actions** tab and require the `CI / test` check before merge. Workflow triggers include pull requests to `main`, pushes to `main` and `arena/**`, and manual dispatch. CI runs Ruff, tests, Bandit, dependency audit, PostgreSQL service provisioning and both image builds. A test failure fails the job.

## API and behavior

- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `POST /tickets`, `GET /tickets` (owner scope; admins see all, pagination/search/filter), `GET /tickets/{id}`
- `PATCH /tickets/{id}` (admin-only), comments, status history, suggestion endpoint
- `POST /assistant` (authenticated; optional OpenAI, documentation-grounded context)
- `GET /knowledge/search?q=...`, `/health/live`, `/health/ready`
- Admin role is enforced by backend, but no self-service role escalation endpoint exists. Provision the first admin securely through a controlled database operation; never expose role assignment publicly.

Ticket transitions are recorded in status history. AI suggestions never mutate tickets or claim resolution. Passwords use PBKDF2 and session tokens are HMAC-signed with configurable expiration. For production use, replace the compact custom token implementation with a vetted OAuth2/OIDC identity provider and review threat model, rate limiting, audit policy, secret rotation, TLS, backups and retention. Request logs exclude credentials and content. CORS defaults only to local frontend origin.

## Database / migrations

SQLAlchemy models define users, tickets, comments, status history, knowledge documents, conversations and AI suggestions. Local startup creates missing tables for ease of demonstration; production must apply versioned migrations before startup. Current first-schema SQL is maintained as `migrations/001_initial.sql`; use a managed migration runner and backup before applying schema changes. SQLite is used for fast unit tests only; PostgreSQL is the supported runtime database.

## Docker and configuration

Multi-stage backend image and non-root frontend/backend processes; Compose private bridge network, readiness checks, restart policies and named PostgreSQL volume. `.env.example` documents local values. Never ship development defaults into production. Set unique `SECRET_KEY`, database credentials, `ENVIRONMENT=production`, CORS origins and optional provider credentials via host secrets. API docs are disabled in production. `/health/live` is process liveness; `/health/ready` checks the database.

## CI/CD

`CI` runs on PRs and relevant pushes, builds both containers and executes tests and security checks. `Publish production images` runs **only on a published GitHub Release** and publishes tagged images to GHCR. It does not deploy to a hosting provider (no hosting account/configuration is assumed and this project has not been deployed). GitHub's `GITHUB_TOKEN` is used for registry publish; package visibility may need adjustment in repository settings. A real hosting provider deployment and post-deploy health verification must be configured after choosing a platform. Do not describe image publishing as deployment.

```mermaid
flowchart LR
  PR[Pull request / push] --> CI[Ruff + pytest + Bandit + audit + Docker builds]
  CI --> Gate[Required status check]
  Release[Published GitHub Release] --> Build[Build version-tagged images]
  Build --> GHCR[GitHub Container Registry]
  GHCR -. hosting deployment intentionally not configured .-> Host[Production host]
```

## Limitations / next steps

No production deployment has been performed, no live model key is included, and no claim is made that the external provider was tested. Docker tests and remote GitHub Actions cannot be truthfully claimed as run unless executed in those environments. Before production: add Alembic-managed reversible migrations, automated admin bootstrap, stricter throttling, OIDC, provider timeout/retry policy, a real document ingestion and chunking/index pipeline, integration/e2e tests with PostgreSQL, backups/restore drills, image scanning/signing, and deployment health gates. Keep synthetic tickets clearly labelled as demos; no fabricated company data is bundled.
