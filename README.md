<div align="center">

<img src="docs/assets/handover-logo.svg" alt="Handover logo" width="104" height="104" />

# Handover

### When someone leaves, the reasons shouldn’t.

**Evidence-backed project knowledge transfer.** Turn scattered project context into reviewable handovers.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Ready-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![CI](https://github.com/aayush-as69/Handover/actions/workflows/ci.yml/badge.svg)](https://github.com/aayush-as69/Handover/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Overview](#why-handover) · [Features](#what-it-does) · [Architecture](#how-it-works) · [Quick start](#quick-start) · [Documentation](#documentation)

<br />

<p><strong><a href="https://handover-2hpd.onrender.com">Live demo</a></strong> · <strong><a href="https://handover-2hpd.onrender.com/tour">Take the tour</a></strong> · the demo password is set by the project team</p>

<a href="https://render.com/deploy?repo=https://github.com/aayush-as69/Handover">
  <img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render" />
</a>

</div>

---

## Why Handover?

When a teammate leaves, their code may remain—but the context behind it often disappears.

Decisions live in meeting notes. Ownership is buried in task boards. Risks are scattered across conversations. Important details may exist only in someone's memory.

**Handover turns those scattered sources into a structured knowledge transfer.** It extracts candidate claims, links every claim to supporting evidence, checks that evidence mechanically, and requires human approval before information is published.

> Not another AI summary. A reviewable record of what the team knows, where it came from, and what still needs attention.

## What it does

<table>
<tr>
<td width="50%" valign="top">

### Evidence-first extraction
- Import notes, chat exports, task CSVs, and public GitHub repositories (admins can import one by name, or upload an exported JSON file).
- Convert source material into addressable chunks.
- Attach evidence references to every extracted claim.
- Use deterministic rules or an optional OpenAI-compatible LLM.

</td>
<td width="50%" valign="top">

### Review before publication
- Inspect claims alongside their source evidence.
- Approve, edit, reject or reopen claims.
- Track immutable claim versions and review history.
- Publish approved claim versions as numbered releases.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Security and privacy
- Mask common secrets before source persistence.
- Enforce role and sensitivity rules on the server.
- Redact email addresses, phone numbers and restricted-role amounts.
- Keep confidential chunks out of remote LLM extraction by default.

</td>
<td width="50%" valign="top">

### Continuity insights
- Detect potential disagreements across sources.
- Generate “Questions Before I Leave” for missing context.
- Identify ownership, decision and risk gaps.
- Let incoming teammates acknowledge a specific release.

</td>
</tr>
</table>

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

Source: [`docs/architecture.mmd`](docs/architecture.mmd).

### Confidence labels

| Label | What it tells you |
|---|---|
| **Quote-verified** | A supporting quote was found and passed mechanical support checks. It is not proof of semantic truth. |
| **Inferred** | Evidence exists, but the claim includes details not fully supported by the evidence. |
| **Conflicting** | Available evidence contradicts the claim. |
| **Unsupported** | No usable supporting quote was found. |

Verification and approval are separate. A person—not the model—decides whether a claim belongs in the published handover.

## Product preview

Handover keeps the important work in focused, role-aware screens.

![A claim with its supporting evidence](docs/assets/screenshots/claim-evidence.png)

The [screenshot gallery](docs/assets/screenshots/README.md) documents the remaining real application captures. The README stays selective; detailed walkthroughs belong in the guides.

## Workspace experience

- **Review queue:** risk-first ordering, status/confidence filters, pagination and keyword search.
- **Claim detail:** supporting quotes, verification notes, disputes, review actions and version history.
- **Conflicts:** inspect the claims behind a disagreement, record a resolution or reopen it.
- **Questions Before I Leave:** find unanswered context, inspect related claims, add an answer or dismiss a question.
- **Sources:** upload by file picker or drag and drop, classify sensitivity, run extraction and search ingested material.
- **Handover:** preview another role, jump between sections, search approved knowledge, publish a numbered release and acknowledge it.
- **Release history:** review sign-offs and acknowledgement counts.
- **Landing page and tour:** a public landing page, plus a six-step guided tour at `/tour` that follows one claim from a masked source to a numbered release. It uses the synthetic CampusEvents project and needs no sign-in.

The workspace uses responsive layouts, light/dark themes, readable typography and keyboard-visible focus states. Pages are served under a strict Content-Security-Policy (`default-src 'self'; style-src 'self'`), so there are no inline styles or scripts, CDNs or web fonts. Search and section navigation are client-side conveniences; authorization and data visibility remain enforced by the server.

## Tech stack

| Layer | Technology |
|---|---|
| Runtime | Python 3.12 |
| Web | FastAPI, Uvicorn, Jinja2 |
| Data | SQLAlchemy, SQLite, PostgreSQL |
| Validation | Pydantic |
| Migrations | Alembic |
| Extraction | Rule-based pipeline, optional OpenAI-compatible provider |
| Repository ingestion | GitHub REST API |
| Testing | Pytest, HTTPX, Playwright |
| Deployment configuration | Render |
| CI | GitHub Actions, SQLite, PostgreSQL 16, pip-audit |

## Quick start

### 1. Clone the repository

```bash
git clone https://github.com/aayush-as69/Handover.git
cd Handover
```

### 2. Create an environment

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.lock -r requirements-dev.txt
```

### 4. Configure demo access

For a local demo, set both variables in the same terminal session before starting the app. The app will create the synthetic project and demo users on startup.

**macOS / Linux**
```bash
export DEMO_MODE=1
export DEMO_PASSWORD=handover123
```

**Windows PowerShell**
```powershell
$env:DEMO_MODE = "1"
$env:DEMO_PASSWORD = "handover123"
```

When `DEMO_MODE` and `DEMO_PASSWORD` are configured, the login page passes the configured demo password to the demo-account selector so a click fills both fields. The value is visible to anyone using that public demo, so use it only with synthetic demo accounts. Never reuse a production credential.

### 5. Start the application

```bash
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/login**.

### Demo accounts

| Username | Role | Intended walkthrough |
|---|---|---|
| `riya` | Admin | Manage sources and extraction |
| `meera` | Approver | Review claims and sign off |
| `kabir` | Viewer | Read and acknowledge a release |
| `rao` | Restricted | Inspect reduced-clearance content |

The demo is synthetic. When `DEMO_MODE=1` and `DEMO_PASSWORD=handover123` are configured, clicking Meera, Riya, Kabir or Mr. Rao fills that member's username and the shared demo password; the visitor still presses Sign in. The password is supplied by the deployment configuration and is visible to users of the public demo. It must only be used for synthetic demo accounts, never production.

## Optional LLM extraction

Handover works with rule-based extraction without a provider key. To enable an OpenAI-compatible provider, configure:

```bash
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=<your-key>
LLM_MODEL=<model-name>
```

Then run:

```bash
python -m app.demo --extract llm
```

Keep keys in environment variables or a secrets manager. Do not commit credentials. Confidential source chunks are withheld from remote extraction by default.

## Testing

Run the local suite:

```bash
python -m pytest -q
```

Run the browser walkthrough tests after installing Playwright and Chromium:

```bash
python -m playwright install chromium
python -m pytest -q tests/test_browser_e2e.py
```

For PostgreSQL testing, set `TEST_DATABASE_URL` to a disposable test database before running pytest.

GitHub Actions runs tests on SQLite and PostgreSQL 16, then audits locked runtime dependencies with `pip-audit`. See the [testing guide](docs/09-testing.md) and [CI workflow](.github/workflows/ci.yml) for the exact checks and current results.

## Documentation

Everything technical lives in [`docs/`](docs/README.md).

| If you want to | Read |
|---|---|
| Understand the product | [Overview](docs/01-project-overview.md) · [Features](docs/FEATURES.md) · [Demo walkthrough](docs/16-demo-walkthrough.md) |
| Set it up and develop | [Development setup](docs/10-development.md) · [Testing](docs/09-testing.md) |
| See how it is built | [Architecture](docs/04-architecture.md) · [Database](docs/05-database-design.md) · [Security](docs/07-security.md) · [Routes](docs/08-api-reference.md) |
| Run it for a team | [Deployment](docs/11-deployment-operations.md) · [Background jobs and monitoring](docs/17-jobs-and-observability.md) |
| Check the quality claims | [Evaluation](docs/18-evaluation.md) · [Limitations and roadmap](docs/13-limitations-roadmap.md) |

## Repository map

```text
Handover/
├── app/
│   ├── extract/          # Rule and optional LLM extraction
│   ├── ingest/           # Parsers, GitHub collection and redaction
│   ├── templates/        # Server-rendered HTML
│   ├── static/           # Stylesheets (style.css, plus landing.css and tour.css), small scripts and images
│   └── *.py              # Routes, domain logic, models and security
├── data/demo/            # Synthetic demonstration project
├── docs/                 # Product and engineering documentation
│   ├── assets/           # Logo and documentation visuals
│   └── architecture.mmd  # Mermaid architecture diagram
├── migrations/           # Alembic migration history
├── scripts/              # Operational helpers
├── tests/                # Unit, integration, security and browser tests
├── .github/workflows/    # CI workflow
├── render.yaml           # Render blueprint
└── requirements*.txt     # Runtime and development dependencies
```

## Security and limitations

Handover is designed with explicit trust boundaries, but it is not a guarantee of perfect data quality or secret detection.

- Mechanical verification checks textual evidence; it cannot establish truth, currentness or completeness.
- Secret detection and field redaction are pattern based and may miss unusual values or mask benign text.
- Conflict and question detection are rule based and require human judgment.
- Live LLM quality has not been verified in the documented CI baseline.
- The demo is deployed on Render at https://handover-2hpd.onrender.com, and the author confirmed it loads and signs in on 11 Nov 2026. It has not had an independent check, and the backup-restore exercise has not been run against the hosted database.
- Request throttling is process-local; use an edge/proxy rate limiter for production.
- Admin is an instance-wide role (approver, viewer and restricted can differ per project), and live-model extraction quality has not been measured yet.

See [Security](docs/07-security.md) and [Limitations](docs/13-limitations-roadmap.md) before using real project data.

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
