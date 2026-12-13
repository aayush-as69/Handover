<div align="center">

<img src="assets/handover-logo.svg" alt="Handover" width="48" />

# 11 — Deployment & Operations

<sub>Handover · Product and engineering documentation</sub>

</div>

---

## 1. Render blueprints

The repository has two Render blueprints. Keep them as separate Render projects so synthetic data and credentials never reach a real environment.

| | `render.yaml` (demo) | `render.production.yaml` (production) |
|---|---|---|
| Services | Web service `handover` | Web service `handover` + worker `handover-worker` (`python -m app.worker`) |
| Database | `handover-db` (free plan: no backups, expires) | `handover-prod-db` (`basic-256mb`, daily backups) |
| Plans | free | starter |
| `autoDeploy` | **true**: every push to `main` redeploys | false: deploy deliberately, after a backup if the release adds migrations |
| Health check | `/health` | `/ready` (database and schema) |
| Demo | `DEMO_MODE=true`, `DEMO_PASSWORD` typed into the dashboard (`sync: false`) | `DEMO_MODE=false`; create the first admin with `python -m app.users create ... --role admin` from the web service shell |
| Jobs | `JOB_MODE` unset (thread) | `JOB_MODE=queue`; the worker sets `MIGRATE_ON_STARTUP=false` |
| Extra settings | — | Generated `METRICS_TOKEN`; optional `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (`sync: false`) in the shared env group |

Both use Python 3.12.7, build with `pip install -r requirements.lock` and start the web service with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

## 2. Production configuration

Both blueprints set:

- `APP_ENV=production`
- `TRUST_PROXY=true`
- `COOKIE_SECURE=true`
- a generated `SECRET_KEY`
- PostgreSQL `DATABASE_URL` from the managed database.

Optionally add `EDGE_SHARED_SECRET` when a Cloudflare-proxied custom domain is used (section 8).

The application itself validates production settings and refuses to start on unsafe combinations: a short or missing `SECRET_KEY`, insecure cookies, a SQLite `DATABASE_URL`, a short `EDGE_SHARED_SECRET`, or (with demo mode on) a weak `DEMO_PASSWORD`. Interactive API docs are disabled in production.

## 3. Startup migration behavior

By default `MIGRATE_ON_STARTUP=true`: start-up upgrades the database to the Alembic head (currently migration `0012`). Back up PostgreSQL before deploying a release that adds a migration, then check `/ready` and the Render logs for migration failures.

When `MIGRATE_ON_STARTUP=false`, start-up does not modify the schema and refuses to start unless the database is already current; run `python -m app.db upgrade` first (for example as a pre-deploy command). In the production blueprint the web service owns migrations and the worker only reads the schema, so on the very first deploy the worker may restart until the web service has migrated.

Migration `0002` added a per-user `session_version` (sessions created before it were signed out once) and database triggers for append-only records; migration `0011` added server-side session records so signing out revokes a cookie.

## 4. Health vs readiness

- `/health`: process liveness only.
- `/ready`: database reachable and migration state current (HTTP 503 otherwise).

The demo blueprint uses `/health`; the production blueprint uses `/ready`, so Render will not route traffic to an instance whose database or schema is not ready.

## 5. Backup

The repository includes a backup/restore test, `scripts/restore_check.py` and a weekly `backup-check` workflow; step-by-step backup and recovery commands are in the [operations runbook](OPERATIONS.md). The core operational rule is: **take a database backup before destructive migration/downgrade or legacy-schema adoption.**

For PostgreSQL, use the normal `pg_dump`/`pg_restore` toolchain appropriate to the deployed database and retain credentials outside source control.

## 6. Restore validation

A backup is useful only if it can be restored. The repository includes `tests/test_backup_restore.py` and `scripts/restore_check.py` for verification of the restore path.

A production operator should test restoration against an isolated database before relying on a backup as a recovery plan.

## 7. Logging

Unexpected application exceptions are logged server-side with request method/path while the browser receives a generic error message.

Do not log API keys, passwords or raw secret material.

## 8. Shared rate limiting at the edge

The application limiter is deliberately retained as a lightweight per-process fallback. For a public deployment, put the custom domain behind a CDN/reverse proxy that enforces shared rate limits. The app supports an optional origin lock through `EDGE_SHARED_SECRET`, which prevents visitors from bypassing those edge rules by calling Render's direct `*.onrender.com` service URL.

### Render + Cloudflare setup

1. Add the public custom domain to Cloudflare and point it to the Render service. Enable the orange-cloud proxy.
2. Generate a random secret of at least 32 characters. Store it as `EDGE_SHARED_SECRET` in the Render service's Environment settings. Do not place it in source control or browser JavaScript.
3. In Cloudflare, create a Request Header Transform Rule for the Handover hostname that sets `X-Handover-Origin-Key` to the exact secret. Apply it to every proxied request, including static assets. Keep the secret value private in the Cloudflare rule.
4. Cloudflare rule limits and available match fields depend on the plan. The Free plan currently supports one rate-limiting rule and path-based matching; Pro supports two rules and additional fields such as request method and source IP. Confirm the current plan capabilities in the [Cloudflare rate-limiting documentation](https://developers.cloudflare.com/waf/rate-limiting-rules/).

- **Free plan:** use one IP-counted rule matching dynamic paths (exclude `/static/`, `/health` and `/ready`). This covers the login route as well as other app routes, while Handover's database-backed failed-login lockouts remain active.
- **Pro or higher:** create one strict rule for `POST /login` and a second broader rule for dynamic application paths, both counted by client IP. Exempt `/health` and `/ready` or give them separate higher thresholds.

Cloudflare's [Request Header Transform Rules](https://developers.cloudflare.com/rules/transform/request-header-modification/) can set the private origin header before forwarding requests. Cloudflare documents `CF-Connecting-IP` as the client IP header it sends to origins over normal proxied traffic; avoid trusting this header from custom Worker subrequests unless that Worker is controlled and reviewed.
5. Save the Render environment change and redeploy. The app rejects requests without the origin header on all paths except `/health` and `/ready`. Render's liveness check therefore continues to work through the direct origin URL.
6. Verify that the custom domain can load and sign in, while a direct request to `https://<service>.onrender.com/login` returns HTTP 403. Then test that repeated requests from one client IP are mitigated by Cloudflare.

Configure the Cloudflare header rule before enabling `EDGE_SHARED_SECRET` in Render, otherwise normal visitors will temporarily receive 403 responses.

When the edge secret is configured, Handover trusts Cloudflare's `CF-Connecting-IP` value for rate limiting only after the private origin header matches. Without the edge secret, the existing Render behavior remains: use the last appended `X-Forwarded-For` entry and ignore earlier client-supplied entries. Keep `TRUST_PROXY=true` only when traffic comes through the trusted Render proxy chain.

The repository cannot create Cloudflare rules or change Render settings in the hosting account. The deployment operator must configure and verify these external settings. The general in-app limiter remains enabled as a fallback.

## 9. Audit and credential guarantees

Claim versions, verification audit events, handover releases, and stored evidence are protected by database triggers as well as ORM guards. Verification may update only the derived `evidence.snippet_verified` flag. A database owner can still disable triggers or rewrite the database, so use least-privilege credentials and retain independent backups.

Authenticated cookies carry the user's `session_version`. Password rotation increments it, invalidating cookies with the previous version. Future credential-reset paths must use `set_user_password()` rather than assigning `password_hash` directly. Hosted demo startup synchronizes `DEMO_PASSWORD` to synthetic demo accounts; changing it rotates those sessions.

## 10. Data volume and ingestion bounds

The review queue already performs filtering, counting and pagination in SQL, returning 50 claims per page. GitHub commits, issues, pull requests and pull-request detail collections are fetched in bounded pages; detailed collections stop at 200 entries and deep details are limited to the newest configured pull requests/commits. The GitHub API remains unauthenticated by default and subject to its rate limits.

Conflict, question and release-history pages still load project-level working sets. Add database-backed pagination to those views before onboarding projects with very large histories.

## 11. Accessibility and responsive QA

Browser coverage checks the login flow on a 390px viewport, verifies accessible names on the sign-in controls and asserts that the page does not overflow horizontally. These automated checks are not a substitute for manual assistive-technology testing. Before release, complete keyboard-only navigation and a screen-reader walkthrough with NVDA on Windows or VoiceOver on macOS/iOS. Check focus order, visible focus, error announcements, form labels, table navigation and reduced-motion behavior.

The global stylesheet remains in place to avoid an unreviewed visual regression during the security work. Keep new component rules grouped by page/component and split the file only alongside visual regression coverage for both light and dark themes.

## 12. Operational limitations

- The demo is deployed at https://handover-6s91.onrender.com from `render.yaml`, which auto-deploys on every push to `main`. The author confirmed on 11 Nov 2026 that it loads and signs in; this repository's tests do not exercise the hosted service, and the restore exercise has not been run against its database.
- Shared edge throttling requires CDN/proxy configuration by the deployment operator; the in-memory limiter alone is not distributed.
- Conflict, question and release-history views still need database pagination for very large projects.
- Live LLM behavior is not part of the ordinary deterministic CI baseline.

## 13. Troubleshooting

### Application refuses to start in production

Check:

```text
APP_ENV
SECRET_KEY
DATABASE_URL
COOKIE_SECURE
EDGE_SHARED_SECRET (when set)
DEMO_PASSWORD (when DEMO_MODE=true)
JOB_MODE (thread or queue)
```

### Migration error

Check:

```bash
python -m app.db status
```

If the database predates Alembic, use `adopt --dry-run` first and back up before adoption.

### `/ready` returns 503

The database may be unreachable or migrations may be behind. Inspect the application logs and migration state.

### Login fails after restart in development

If `SECRET_KEY` is not set, the application intentionally generates a temporary key and existing sessions end after restart.
