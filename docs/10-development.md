<div align="center">

<img src="assets/handover-logo.svg" alt="Handover" width="48" />

# 10 — Development Setup

<sub>Handover · Product and engineering documentation</sub>

</div>

---

## 1. Prerequisites

- Python 3.12 recommended (the CI/deployment target).
- Git.
- Optional PostgreSQL 16 for production-like local testing.
- Optional Chromium/Playwright for browser E2E.

## 2. Windows PowerShell

```powershell
git clone https://github.com/aayush-as69/Handover.git
cd Handover
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.lock -r requirements-dev.txt
```

Run:

```powershell
python -m pytest -q
python -m app.demo --extract rules
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/login. To sign in as a demo user, set `DEMO_MODE` and `DEMO_PASSWORD` first (see section 7).

## 3. Linux/macOS

```bash
git clone https://github.com/aayush-as69/Handover.git
cd Handover
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.lock -r requirements-dev.txt
python -m pytest -q
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/login (set `DEMO_MODE` and `DEMO_PASSWORD` first to sign in as a demo user; see section 7).

## 4. Dependency files

| File | Meaning |
|---|---|
| `requirements.txt` | Direct runtime dependencies with minimum versions |
| `requirements.lock` | Exact resolved runtime versions used for reproducible installation/deployment |
| `requirements-dev.txt` | Runtime requirements plus testing/development tools |

For reproducible development, install the lock file together with development requirements.

## 5. Environment variables

The application reads the process environment only; it does not load a `.env` file. `.env.example` lists the variables for reference: export them in your shell, set them in your IDE's run configuration, or set them in the hosting dashboard. Defaults come from `app/config.py`.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `APP_ENV` | no | `development` | `development`, `test` or `production`; production enables strict validation and disables `/docs` |
| `DATABASE_URL` | production | `sqlite:///./handover.db` | Database URL; PostgreSQL required in production (`postgres://` URLs are converted for psycopg 3) |
| `SECRET_KEY` | production | random per start | Session signing secret; production requires 32+ characters |
| `COOKIE_SECURE` | production behavior | on in production | Secure session cookie and HSTS; production cannot disable it |
| `TRUST_PROXY` | deployment-dependent | on in production | Trust the final `X-Forwarded-For` entry behind a trusted proxy |
| `EDGE_SHARED_SECRET` | no | — | Optional origin lock checked against the `X-Handover-Origin-Key` header; 32+ characters in production |
| `DEMO_MODE` | no | off | Enables the synthetic demo bootstrap at start-up |
| `DEMO_PASSWORD` | with demo mode | — | Password for demo users; production requires 10+ characters and not a common password |
| `JOB_MODE` | no | `thread` | `thread` or `queue` (run `python -m app.worker`) |
| `MIGRATE_ON_STARTUP` | no | `true` | When false, start-up requires the schema to be current already |
| `RATE_LIMIT_PER_MIN` | no | `300` | In-memory general request limit; `0` disables it |
| `LOGIN_RATE_PER_MIN` | no | `30` | In-memory login POST limit; `0` disables it |
| `METRICS_TOKEN` | no | — | Bearer token for `/metrics` |
| `LLM_BASE_URL` | optional | — | OpenAI-compatible provider base URL |
| `LLM_API_KEY` | optional | — | Provider key; never commit it |
| `LLM_MODEL` | optional | — | Provider model identifier |
| `NEW_USER_PASSWORD` | no | — | Non-interactive password for `python -m app.users` |
| `TEST_DATABASE_URL` | tests only | — | Run the test suite against a disposable PostgreSQL database |
| `LIVE_LLM_TEST` | tests only | — | `1` enables the opt-in live provider test |

## 6. Database commands

```bash
python -m app.db status                      # current, behind or unmigrated
python -m app.db upgrade                     # apply migrations
python -m app.db adopt --dry-run             # inspect adopting a pre-Alembic database
python -m app.db downgrade <revision> --yes  # roll back (take a backup first)
```

The application migrates on start-up when `MIGRATE_ON_STARTUP=true` (the default).

## 7. Demo

The demo is synthetic. To run it locally, set both variables in the terminal that starts the server, choosing your own password:

```bash
export DEMO_MODE=1
export DEMO_PASSWORD='<choose-a-demo-password>'
uvicorn app.main:app --reload
```

On start-up the app loads the CampusEvents project and users from `data/demo/`. `python -m app.demo` does the same from the command line (`--extract rules` also creates draft claims and seeds review examples; `--extract llm` uses the `LLM_*` settings). If `DEMO_PASSWORD` is supplied, demo users receive password hashes.

The demo usernames are:

- `meera` — approver
- `riya` — admin
- `kabir` — viewer
- `rao` — restricted

In demo mode the login page fills the demo password when a visitor picks a demo member, so the value is visible to anyone using that demo. Never use a real or production password.

Outside demo mode, create people with `python -m app.users create --username <name> --name "<Display Name>" --role admin|approver|viewer|restricted`; the password is prompted for (or read from `NEW_USER_PASSWORD`).

## 8. Coding/documentation rules

- Keep business logic out of templates.
- Keep access rules centralized in `app/access.py`.
- Treat model output as untrusted input.
- Add tests for security/integrity-sensitive behavior.
- Do not weaken fail-closed behavior for convenience.
- Keep pages CSP-clean: put styles in a stylesheet and scripts in a file under `app/static/`. Inline `style=""`, `<style>`, `<script>` and `onclick=`-style handlers are silently blocked.
- Do not rely on a font being installed. The serif stack falls back to Georgia on Windows, which only has regular and bold weights, so check headings in a browser on more than one platform.
- Form-field rules (`input{width:100%}`) must not leak onto checkboxes and radios; `style.css` has an override for them.
- Update documentation when behavior changes.

## 9. Tech stack

| Layer | Technology |
|---|---|
| Runtime | Python 3.12 |
| Web | FastAPI, Uvicorn, Jinja2 |
| Data | SQLAlchemy 2, SQLite, PostgreSQL |
| Validation | Pydantic |
| Migrations | Alembic |
| Extraction | Rule-based pipeline, optional OpenAI-compatible provider |
| Repository ingestion | GitHub REST API |
| Testing | Pytest, HTTPX, Playwright |
| Deployment | Render blueprints (`render.yaml` demo, `render.production.yaml` production) |
| CI | GitHub Actions: SQLite, PostgreSQL 16, browser tests, benchmark, `pip-audit`; weekly backup check |

## 10. Repository map

```text
Handover/
├── app/
│   ├── extract/          # Rule and optional LLM extraction, verification input
│   ├── ingest/           # Parsers (notes, chat, Slack, Jira, tasks), GitHub collection, secret redaction
│   ├── templates/        # Server-rendered HTML
│   ├── static/           # style.css, plus landing.css and tour.css for the public pages; small scripts (no inline scripts or styles: CSP)
│   ├── throttle.py       # Request rate limiter and login lockout (the one throttling module)
│   ├── metrics.py        # Counters, latency histogram, JSON access log
│   ├── jobs.py, worker.py  # Background jobs: thread mode or queue + worker
│   └── *.py              # Routes, domain logic, models, access rules
├── data/demo/            # Synthetic demonstration project
├── data/eval/            # Labelled set for extraction quality
├── docs/                 # Product and engineering documentation, evaluation reports
├── migrations/           # Alembic history
├── scripts/              # Operational helpers
├── tests/                # Unit, integration, security, browser tests
│   └── evals/            # Evaluation fixtures and runner
├── .github/workflows/    # ci.yml, backup-check.yml
├── render.yaml           # Render demo blueprint
└── render.production.yaml  # Render production blueprint (web + worker)
```

## 11. Optional LLM extraction

The built-in extractor needs no key but reads only structured sources (notes, task files). To read chat, set an
OpenAI-compatible provider:

```bash
export LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
export LLM_API_KEY=<your-key>
export LLM_MODEL=<model-name>
python -m app.demo --extract llm
```

Keep keys in environment variables or a secrets manager; never commit them. Confidential chunks are withheld from
remote extraction by default, and anything a model writes back is passed through secret masking before it is saved.
Measure a provider with `python -m tests.evals.runner --engine llm` (see [18 — Evaluation](18-evaluation.md)).

## 12. Running the tests

```bash
python -m pytest -q                                   # everything except browser tests when Chromium is absent
python -m playwright install chromium
python -m pytest -q tests/test_browser_e2e.py         # browser walkthrough
TEST_DATABASE_URL=postgresql://... python -m pytest -q   # against a disposable PostgreSQL database
```
