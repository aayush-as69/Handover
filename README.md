<div align="center">

<img src="docs/assets/handover-logo.svg" alt="Handover logo" width="104" height="104" />

# Handover

### When someone leaves, the reasons shouldn’t.

**Evidence-backed project knowledge transfer.** Turn scattered project context into reviewable handovers.

[![CI](https://github.com/aayush-as69/Handover/actions/workflows/ci.yml/badge.svg)](https://github.com/aayush-as69/Handover/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.162-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

<p><strong><a href="https://handover-6s91.onrender.com">Live demo</a></strong> · <strong><a href="https://handover-6s91.onrender.com/tour">Take the tour</a></strong> · the demo password is set by the project team</p>

<a href="https://render.com/deploy?repo=https://github.com/aayush-as69/Handover">
  <img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render" />
</a>

</div>

---

## Table of contents

- [Why Handover?](#why-handover)
- [Features](#features)
- [How it works](#how-it-works)
- [Product preview](#product-preview)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Command-line tools](#command-line-tools)
- [Routes](#routes)
- [Testing and CI](#testing-and-ci)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Security and limitations](#security-and-limitations)
- [Contributing](#contributing)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Why Handover?

When a teammate leaves, their code may remain, but the context behind it often disappears.

Decisions live in meeting notes. Ownership is buried in task boards. Risks are scattered across conversations. Important details may exist only in someone's memory.

**Handover turns those scattered sources into a structured knowledge transfer.** It extracts candidate claims, links every claim to supporting evidence, checks that evidence mechanically, and requires human approval before information is published.

> Not another AI summary. A reviewable record of what the team knows, where it came from, and what still needs attention.

## Features

<table>
<tr>
<td width="50%" valign="top">

### Evidence-first extraction
- Import meeting notes, chat exports (including Slack exports), task CSVs (including Jira CSV) and public GitHub repositories (admins import one by `owner/name` or upload an exported JSON file).
- Convert source material into addressable chunks with SHA-256 de-duplication.
- Attach evidence references to every extracted claim.
- Use deterministic rules (run inline) or an optional OpenAI-compatible LLM (run as a background job).
- Optional, advisory semantic second opinion from a model; it never raises a label.

</td>
<td width="50%" valign="top">

### Review before publication
- Risk-first review queue with filters, search, pagination and bulk approval.
- Claim detail with quotes, verification notes, a four-question review guide, connections and reviewer comments.
- Approve, edit, reject or reopen claims; immutable claim versions and audit history.
- Publish approved claim versions as numbered releases; compare releases and acknowledge them.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Security and privacy
- Mask common secrets before source persistence and in model output.
- Enforce role and sensitivity rules on the server, per project.
- Redact email addresses, phone numbers and restricted-role amounts.
- Keep confidential chunks out of remote LLM calls by default.
- Strict CSP, CSRF on every form, login lockout and request rate limiting.

</td>
<td width="50%" valign="top">

### Continuity insights
- Detect potential disagreements across sources.
- Generate “Questions Before I Leave” for missing context.
- Takeover brief (also exported as JSON and Markdown) and a guided onboarding walkthrough for the incoming owner.
- Decision timeline, bus-factor view, evidence freshness and an extraction-quality dashboard.

</td>
</tr>
</table>

**Workspace:** multiple projects with per-project roles, teams that can be added to a project in one step, a personal inbox, search, an audit log, light/dark themes and keyboard-visible focus states. A public landing page and a six-step guided tour at `/tour` follow one claim from a masked source to a numbered release using the synthetic CampusEvents project, with no sign-in.

## How it works

```mermaid
flowchart LR
    U[Browser] --> W[FastAPI + Jinja]
    W --> A[Auth + Access Control]
    W --> H[Handover / Review Logic]
    W --> I[Ingestion]
    W --> E[Extraction]
    W --> C[Conflicts + Questions]
    W --> R[Release + Acknowledgement]

    I --> P[Parsers]
    P --> S[Secret Redaction]
    S --> DB[(SQLAlchemy DB)]

    E --> RE[Rule Extractor]
    E --> LE[Optional LLM Extractor]
    LE --> LP[OpenAI-compatible Provider]
    E --> V[Mechanical Verification]
    V --> DB

    A --> DB
    H --> DB
    C --> DB
    R --> DB

    GH[Public GitHub REST API] --> I
    DB --> PG[PostgreSQL / SQLite]
```

Source: [`docs/architecture.mmd`](docs/architecture.mmd). LLM extraction runs as a background job: on a thread in the web process (`JOB_MODE=thread`, default) or in a separate worker (`JOB_MODE=queue` with `python -m app.worker`). See [Architecture](docs/04-architecture.md) and [Background jobs](docs/17-jobs-and-observability.md).

### Confidence labels

| Label | What it tells you |
|---|---|
| **Quote-verified** | A supporting quote was found and passed mechanical support checks. It is not proof of semantic truth. |
| **Inferred** | Evidence exists, but the claim includes details not fully supported by the evidence. |
| **Conflicting** | Available evidence contradicts the claim. |
| **Unsupported** | No usable supporting quote was found. |

Verification and approval are separate. A person, not the model, decides whether a claim belongs in the published handover.

## Product preview

![A claim with its supporting evidence](docs/assets/screenshots/claim-evidence.png)

The [screenshot gallery](docs/assets/screenshots/README.md) has the remaining captures (review queue, conflicts, questions, release, mobile).

Pages are served under a strict Content-Security-Policy (`default-src 'self'; style-src 'self'; frame-ancestors 'none'`): no inline styles or scripts, CDNs or web fonts. Search and section navigation are client-side conveniences; authorization and data visibility are enforced by the server.

## Tech stack

| Layer | Technology |
|---|---|
| Runtime | Python 3.12 |
| Web | FastAPI, Uvicorn, Jinja2, Starlette sessions |
| Data | SQLAlchemy 2, PostgreSQL (production), SQLite (development and tests), psycopg 3 |
| Validation | Pydantic 2 |
| Migrations | Alembic (`0001` to `0012`) |
| Extraction | Rule-based pipeline; optional OpenAI-compatible provider over HTTPX |
| Repository ingestion | GitHub REST API (unauthenticated, public repositories) |
| Testing | Pytest, Starlette TestClient, Playwright |
| Deployment | Render blueprints (`render.yaml`, `render.production.yaml`) |
| CI | GitHub Actions: SQLite, PostgreSQL 16, browser tests, benchmark, `pip-audit` |

Exact runtime versions are pinned in [`requirements.lock`](requirements.lock).

## Getting started

### Prerequisites

- Python 3.12 (the CI and deployment target)
- Git
- Optional: PostgreSQL 16 for production-like testing, Chromium (via Playwright) for browser tests

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/aayush-as69/Handover.git
cd Handover
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.lock -r requirements-dev.txt
```

### 3. Configure

The app reads settings from the process environment; it does not load a `.env` file by itself. [`.env.example`](.env.example) lists the variables, and [Configuration](#configuration) explains each one. With nothing set, the app runs in development mode on a local SQLite file (`./handover.db`) and applies migrations on start-up.

For a local demo, enable demo mode and choose your own demo password in the same terminal session:

```bash
export DEMO_MODE=1
export DEMO_PASSWORD='<choose-a-demo-password>'
```

Windows PowerShell:

```powershell
$env:DEMO_MODE = "1"
$env:DEMO_PASSWORD = "<choose-a-demo-password>"
```

On start-up the app creates the synthetic CampusEvents project from `data/demo/` and gives the demo users that password. In demo mode the login page lets a visitor click a demo member to fill the username and the demo password, so the value is visible to anyone using the demo. Use it only for synthetic accounts, never for a real credential.

### 4. Run

```bash
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/login>. In development, interactive API docs are at `/docs` (disabled in production).

### Demo accounts

| Username | Role | Intended walkthrough |
|---|---|---|
| `riya` | Admin | Manage sources and extraction |
| `meera` | Approver | Review claims and sign off |
| `kabir` | Viewer | Read and acknowledge a release |
| `rao` | Restricted | Inspect reduced-clearance content |

To load the demo from the command line instead (and optionally extract draft claims), run `python -m app.demo --extract rules`.

### Without demo mode

Create people with the user CLI; the password is prompted for (or read from `NEW_USER_PASSWORD`), never passed as an argument:

```bash
python -m app.users create --username you --name "Your Name" --role admin
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | `development`, `test` or `production`. Production refuses to start with unsafe settings. |
| `DATABASE_URL` | `sqlite:///./handover.db` | Database URL. `postgres://` and `postgresql://` URLs are converted to psycopg 3. Production requires PostgreSQL. |
| `SECRET_KEY` | random per start | Session signing key. Required in production (32+ characters); without it, sessions end on restart. |
| `COOKIE_SECURE` | on in production | Secure session cookie and HSTS. Cannot be off in production. |
| `TRUST_PROXY` | on in production | Read the client address from the last `X-Forwarded-For` entry. Only behind a trusted proxy. |
| `EDGE_SHARED_SECRET` | — | Optional origin lock: requests without a matching `X-Handover-Origin-Key` header get 403 (except `/health`, `/ready`). 32+ characters in production. |
| `DEMO_MODE` | off | Create the synthetic demo project and users on start-up. |
| `DEMO_PASSWORD` | — | Password for demo users (needed with `DEMO_MODE`). Production requires 10+ characters and not a common password. |
| `JOB_MODE` | `thread` | `thread` (jobs in the web process) or `queue` (separate `python -m app.worker`). |
| `MIGRATE_ON_STARTUP` | `true` | Apply migrations at start-up. When `false`, the app refuses to start unless the schema is current. |
| `RATE_LIMIT_PER_MIN` | `300` | Per-address request limit, per process. `0` disables it. |
| `LOGIN_RATE_PER_MIN` | `30` | Per-address login POST limit, per process. `0` disables it. |
| `METRICS_TOKEN` | — | Bearer token for `/metrics` (admins can also view it when signed in). |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | — | Optional OpenAI-compatible provider; all three are required together. |
| `NEW_USER_PASSWORD` | — | Password for `python -m app.users` in scripted setup. |
| `TEST_DATABASE_URL` | — | Tests only: run the suite against a disposable PostgreSQL database. |

Keep secrets in environment variables or a secrets manager; never commit them.

### Optional LLM extraction

The rule-based extractor needs no key but reads only structured sources (notes, task files). To read chat with a model, set an OpenAI-compatible provider, for example Gemini's OpenAI-compatible endpoint:

```bash
export LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
export LLM_API_KEY=<your-key>
export LLM_MODEL=<model-name>
python -m app.demo --extract llm
```

Confidential source chunks are withheld from remote extraction by default, and model output is passed through secret masking before it is stored.

## Command-line tools

| Command | Purpose |
|---|---|
| `uvicorn app.main:app --reload` | Run the web app locally |
| `python -m app.worker [--once] [--poll SECONDS]` | Background worker for `JOB_MODE=queue` |
| `python -m app.demo [--extract rules\|llm]` | Load the synthetic demo project and optionally extract claims |
| `python -m app.users create\|set-password\|list` | Manage people outside demo mode |
| `python -m app.db status\|upgrade\|adopt [--dry-run]\|downgrade <rev> --yes` | Migration state, upgrade, adopt a pre-Alembic database, roll back |
| `python -m app.quality --engine rules\|llm` | Score an extractor on the labelled set in `data/eval/` |
| `python -m tests.evals.runner --engine rules\|llm` | Trust-check and extractor evaluations ([details](tests/evals/README.md)) |
| `python scripts/benchmark.py --sizes 100 1000` | Page timing benchmark on synthetic projects |
| `python scripts/restore_check.py <DATABASE_URL> [--smoke]` | Dump, restore into a scratch database and compare every table |

## Routes

Handover is a server-rendered app; state-changing forms require a CSRF token and authorization is checked on the server.

| Area | Routes |
|---|---|
| Public | `/`, `/tour`, `/login`, `/health`, `/ready` |
| Review (admin/approver) | `/review`, `/review/claims/{id}`, `/review/chunks/{id}`, `/review/bulk`, `/conflicts`, `/questions`, `/freshness`, `/bus-factor`, `/audit`, `/quality` |
| Handover (signed in) | `/handover`, `/handover/brief`, `/handover/export.json`, `/handover/export.md`, `/onboarding`, `/handover/releases` (reviewers) |
| Workspace (signed in) | `/inbox`, `/search`, `/timeline`, `/guide`, `/projects` |
| Sources (admin) | `/admin/sources` plus upload, GitHub import, extraction and semantic check |
| Operators | `/metrics` (bearer token or admin session) |

The full list with methods and permissions is in the [route reference](docs/08-api-reference.md).

## Testing and CI

```bash
python -m pytest -q
```

Browser walkthrough tests need Chromium:

```bash
python -m playwright install chromium
python -m pytest -q tests/test_browser_e2e.py
```

Run against PostgreSQL by pointing `TEST_DATABASE_URL` at a disposable database:

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/handover_test python -m pytest -q
```

[`ci.yml`](.github/workflows/ci.yml) runs on every push and pull request: browser tests, the full suite and a page-timing benchmark on SQLite; the full suite on PostgreSQL 16; and `pip-audit` on `requirements.lock`. [`backup-check.yml`](.github/workflows/backup-check.yml) runs a weekly restore check when the `BACKUP_CHECK_DATABASE_URL` secret is set. See the [testing guide](docs/09-testing.md).

## Deployment

Two Render blueprints are included:

| Blueprint | Purpose | Services | Auto-deploy | Health check |
|---|---|---|---|---|
| [`render.yaml`](render.yaml) | Free public demo | Web service + free PostgreSQL, `DEMO_MODE=true`, `DEMO_PASSWORD` typed into the dashboard | **On** (every push to `main`) | `/health` |
| [`render.production.yaml`](render.production.yaml) | Real deployment | Web service + worker (`JOB_MODE=queue`) + paid PostgreSQL, demo off, generated `METRICS_TOKEN` | Off | `/ready` |

Both build with `pip install -r requirements.lock` and start with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. The demo runs at <https://handover-6s91.onrender.com>. See [Deployment and operations](docs/11-deployment-operations.md) and the [operations runbook](docs/OPERATIONS.md) for backups, recovery, edge rate limiting and migrations.

## Project structure

```text
Handover/
├── app/
│   ├── extract/          # Rule and optional LLM extraction (pipeline, prompt, validation)
│   ├── ingest/           # Parsers (notes, chat, Slack, Jira, tasks), GitHub collection, secret redaction
│   ├── templates/        # Server-rendered HTML (Jinja2)
│   ├── static/           # style.css, landing.css, tour.css and small scripts (no inline code: CSP)
│   ├── main.py           # App factory, middleware, health/ready/metrics
│   ├── config.py         # Settings and production validation
│   ├── access.py         # Role and sensitivity rules (single place)
│   ├── jobs.py, worker.py  # Background jobs: thread mode or queue + worker
│   ├── db.py             # Engine, sessions, migrations CLI
│   └── *.py              # Routes (*_web.py), domain logic, models, security, metrics, throttling
├── data/demo/            # Synthetic CampusEvents demo project
├── data/eval/            # Labelled set for extraction quality
├── docs/                 # Product and engineering documentation, evaluation reports
├── migrations/           # Alembic history (0001 to 0012)
├── scripts/              # benchmark.py, restore_check.py
├── tests/                # Unit, integration, security and browser tests; tests/evals/
├── .github/workflows/    # ci.yml, backup-check.yml
├── render.yaml           # Render demo blueprint
├── render.production.yaml  # Render production blueprint
└── requirements*.txt, requirements.lock
```

## Documentation

Everything technical lives in [`docs/`](docs/README.md).

| If you want to | Read |
|---|---|
| Understand the product | [Overview](docs/01-project-overview.md) · [Features](docs/FEATURES.md) · [Demo walkthrough](docs/16-demo-walkthrough.md) · [User and demo guide](docs/12-user-demo-guide.md) |
| Set it up and develop | [Development setup](docs/10-development.md) · [Testing](docs/09-testing.md) |
| See how it is built | [Architecture](docs/04-architecture.md) · [Database](docs/05-database-design.md) · [Security](docs/07-security.md) · [Routes](docs/08-api-reference.md) |
| Run it for a team | [Deployment](docs/11-deployment-operations.md) · [Operations runbook](docs/OPERATIONS.md) · [Background jobs and monitoring](docs/17-jobs-and-observability.md) |
| Check the quality claims | [Evaluation](docs/18-evaluation.md) · [Production readiness](docs/PRODUCTION_READINESS.md) · [Limitations and roadmap](docs/13-limitations-roadmap.md) |
| Report a vulnerability | [Security policy](SECURITY.md) |

## Security and limitations

Handover is designed with explicit trust boundaries, but it is not a guarantee of perfect data quality or secret detection.

- Mechanical verification checks textual evidence; it cannot establish truth, currentness or completeness.
- Secret detection and field redaction are pattern based and may miss unusual values or mask benign text.
- Conflict and question detection are rule based and require human judgment.
- Live LLM quality has not been verified in the documented CI baseline.
- The demo is deployed on Render at https://handover-6s91.onrender.com, and the author confirmed it loads and signs in on 11 Nov 2026. It has not had an independent check, and the backup-restore exercise has not been run against the hosted database.
- Request throttling is process-local; use an edge/proxy rate limiter for production.
- Admin is an instance-wide role (approver, viewer and restricted can differ per project), and live-model extraction quality has not been measured yet.
- There has been no independent security audit or penetration test.

See [Security](docs/07-security.md), [Limitations](docs/13-limitations-roadmap.md) and the [security policy](SECURITY.md) before using real project data.

## Contributing

1. Read the [development guide](docs/10-development.md).
2. Keep access rules centralized and fail closed.
3. Treat source material and model output as untrusted input.
4. Add tests for behavior and security-sensitive changes.
5. Keep the front end CSP-clean: put styles in a stylesheet and scripts in a file under `app/static/`. Inline `style=""`, `<style>`, `<script>` and `onclick=`-style handlers are silently blocked by the browser. Check new pages in a real browser, not only in tests.
6. Update relevant documentation when behavior changes.

## Acknowledgements

Built for **CodeFrontier Hackathon · Team STARTEND · Round 2: The Build**.

The project was solo developed by **Aayush Singh**. AI tools assisted with planning and implementation; the code and project decisions were reviewed by the author.

## License

Released under the [MIT License](LICENSE).

---

<div align="center">

**Handover — preserve the context behind the code.**

<sub>Made for teams that want their knowledge to outlast the handoff.</sub>

</div>
