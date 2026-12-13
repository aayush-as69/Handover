<div align="center">

<img src="assets/handover-logo.svg" alt="Handover" width="56" />

# 08 — API & Route Reference

<sub>Handover · Product and engineering reference</sub>

</div>

> [Documentation index](README.md) · [Project home](../README.md)

---

Handover is primarily a server-rendered web application. Interactive FastAPI docs (`/docs`) and the OpenAPI schema (`/openapi.json`) are available only outside production (`APP_ENV=production` disables them). This reference documents the implemented browser, export and operator routes.

Every state-changing form posts a CSRF token. "Reviewer" below means the admin or approver role in the current project; admin is an instance-wide role.

## Public/system routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Public landing page when signed out; redirects to review or handover when signed in |
| GET | `/tour` | Public six-step guided tour using the synthetic CampusEvents project. No sign-in needed. Interactivity comes from `static/tour.js`; every step is also readable without JavaScript |
| GET | `/login` | Login page |
| POST | `/login` | Authenticate a user (separately rate-limited and protected by a database-backed lockout) |
| POST | `/logout` | End the session (the server-side session row is revoked) |
| GET | `/health` | Liveness; process is up. Returns `{"status": "ok", "version": ...}` |
| GET | `/ready` | Readiness; database reachable and migrations current (503 otherwise) |
| GET | `/metrics` | Prometheus text, or JSON with `?format=json`. Needs `Authorization: Bearer <METRICS_TOKEN>` or an admin session; otherwise 404 |

## Review routes

| Method | Route | Auth |
|---|---|---|
| GET | `/review` | reviewer |
| GET | `/review/claims/{claim_id}` | reviewer |
| POST | `/review/claims/{claim_id}/{action}` | reviewer + CSRF |
| GET | `/review/chunks/{chunk_id}` | reviewer |
| GET | `/review/bulk` | reviewer |
| POST | `/review/bulk` | reviewer + CSRF; approve several clean (quote-verified, undisputed) claims at once; each is re-checked on submit |
| POST | `/review/comments/{claim_id}` | reviewer + CSRF; add a discussion comment to a claim |

Supported claim actions are `approve`, `reject`, `reopen` and `edit`.

## Handover routes

| Method | Route | Auth |
|---|---|---|
| GET | `/handover` | signed-in user |
| GET | `/handover/brief` | signed-in user; takeover brief built only from claims the role may read (`view_as` lets reviewers preview another role) |
| GET | `/handover/export.json` | signed-in user; the brief as JSON (404 if nothing is published for the role) |
| GET | `/handover/export.md` | signed-in user; the brief as Markdown |
| GET | `/onboarding` | signed-in user; guided takeover walkthrough (`step` parameter) |
| POST | `/onboarding/done` | signed-in user + CSRF; mark a walkthrough step as read |
| GET | `/handover/releases` | reviewer; release history, sign-offs, acknowledgement counts and changes between releases |
| POST | `/handover/{action}` | signed-in user + CSRF |

Supported handover actions are `approve` (sign off a numbered release), `withdraw` and `acknowledge`.

## Source administration routes

| Method | Route | Auth |
|---|---|---|
| GET | `/admin/sources` | admin |
| POST | `/admin/sources/upload` | admin + CSRF; file upload with `kind` and `sensitivity` |
| POST | `/admin/sources/github` | admin + CSRF; imports a public repository by `owner/name` or address |
| POST | `/admin/sources/extract` | admin + CSRF; `engine=rules` runs inline, `engine=llm` starts a background job |
| POST | `/admin/sources/semantic` | admin + CSRF; optional advisory semantic check by a model |

## Conflict/question routes

| Method | Route | Auth |
|---|---|---|
| GET | `/conflicts` | reviewer |
| POST | `/conflicts/detect` | reviewer + CSRF |
| POST | `/conflicts/{conflict_id}/{action}` | reviewer + CSRF; actions `resolve`, `reopen` |
| GET | `/questions` | reviewer |
| POST | `/questions/refresh` | reviewer + CSRF |
| POST | `/questions/{question_id}/{action}` | reviewer + CSRF; actions `answer`, `dismiss`, `reopen` |

## Workspace routes

| Method | Route | Auth |
|---|---|---|
| GET | `/inbox` | signed-in user; what needs this person's attention in the current project |
| GET | `/search` | signed-in user; claims (and questions, for reviewers) within the role's reach (`q`) |
| GET | `/guide` | signed-in user (explains the product; steps differ by role) |
| GET | `/timeline` | signed-in user; approved claims the role may read (`type`, `drafts` filters; drafts for reviewers only) |
| GET | `/bus-factor` | reviewer |
| GET | `/freshness` | reviewer; age of the newest dated evidence behind each claim |
| GET | `/quality` | reviewer; shows the committed extraction reports in `docs/quality/` (never runs a model) |
| GET | `/audit` | reviewer; `kind`, `actor`, `q`, `start`, `end` filters; entries above the role's clearance are left out |
| GET | `/projects` | signed-in user; lists only projects the user belongs to (admins see all) |
| POST | `/projects/switch` | member of the project + CSRF |
| POST | `/projects/new` | admin + CSRF |
| POST | `/projects/{project_id}/members/{action}` | admin + CSRF; actions `add`, `role`, `remove` |
| POST | `/projects/{project_id}/teams/add` | admin + CSRF; copies a team's current members into the project |
| POST | `/teams/new` | admin + CSRF |
| POST | `/teams/{team_id}/members/{action}` | admin + CSRF; actions `add`, `remove` |

## `/health` vs `/ready`

`/health` is a **liveness** endpoint. It reports that the application process is running and does not assert database health.

`/ready` is a **readiness** endpoint. It checks whether the database is reachable and whether the migration state matches the current migration head. It returns HTTP 503 when not ready.

## Error behavior

The application renders user-facing error pages for HTTP errors and uses a generic 500 response for unexpected exceptions. Review access intentionally returns “not found” when a claim exists but is above the user's clearance, avoiding information disclosure about hidden records.


---

[← Documentation index](README.md) · [Project home](../README.md)
