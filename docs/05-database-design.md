<div align="center">

<img src="assets/handover-logo.svg" alt="Handover" width="56" />

# 05 — Database Design

<sub>Handover · Product requirements and engineering reference</sub>

</div>

> [Documentation index](README.md) · [Project home](../README.md)

---

## 1. Database technology

SQLAlchemy is the persistence layer. PostgreSQL is the production/deployment target; SQLite is used for local development and tests.

Alembic owns migration history. The repository has a numbered series of migrations (`0001` to `0012` at the time of writing) and explicit handling for databases created before migration history existed. Migrations that add indexes use `IF NOT EXISTS`, because a database adopted from the current models may already have them.

## 2. Entities

### User

Stores login identity and role.

Key fields: `id`, `username` (unique), `display_name`, `role`, `password_hash`, `session_version`.

`role` is the user's instance-wide role; admin applies to every project. `session_version` is carried in the session cookie and incremented on password change, which signs the person out everywhere.

### Project

Represents the project being handed over.

Key fields: `id`, `name`, `description`, `outgoing_member`, `created_at`.

Relationships: one project has many sources and claims.

Project names are unique ignoring case, enforced by the unique index `uq_projects_name_lower` on `lower(name)` (migration `0012`). The create-project page still checks first and shows a friendly message; the index closes the race where two admins submit the same name at once. If an existing database already has names that differ only by case, the migration leaves the index out rather than fail the upgrade, and the page-level check still applies.

### Source

Represents an ingested project source.

Key fields: `project_id`, `kind`, `name`, `origin`, `sensitivity`, `content_hash`, `ingested_at`.

Constraint: `(project_id, content_hash)` is unique.

### Chunk

An addressable piece of source text.

Key fields: `source_id`, `idx`, `text`, `locator`, `author`, `occurred_at`, `sensitivity`, `redacted`.

Constraint: `(source_id, idx)` is unique.

### Claim

The central knowledge unit.

Key fields include statement, type, topic/value, owner, confidence, sensitivity, review status, version, extractor, verification note and semantic advisory fields.

A claim has evidence, versions and audit events.

### Evidence

Connects a claim to a source chunk and stores the exact snippet used as evidence.

The stored evidence content is guarded against later modification/deletion.

### ClaimVersion

Append-only snapshot of claim state after each recorded change.

Constraint: `(claim_id, version)` is unique.

### Handover

One handover per project.

Constraint: `project_id` is unique.

### HandoverRelease

Immutable sign-off snapshot represented as claim/version pairs.

Constraint: `(handover_id, number)` is unique.

### Acknowledgement

Records that one user acknowledged one release.

Constraint: `(release_id, user_id)` is unique.

### Conflict

Represents a mechanically detected disagreement between claims.

Constraint: `(project_id, key)` is unique.

### Question

Represents a generated “Questions Before I Leave” gap.

Constraint: `(project_id, key)` is unique.

### AuditEvent

Append-only record of verification and related claim events.

### LoginAttempt

Persistent failed-login evidence used for throttling/lockout across restarts and workers.

### ProjectMember

Who may work in a project. An optional per-project `role` (not admin) overrides the person's default role in that project; NULL keeps the default. Admins reach every project; everyone else needs a row here.

Constraint: `(project_id, user_id)` is unique.

### HandoverReleaseClaim

One claim, at one version, inside one release, with its position. Append-only like the release itself (migration `0010`).

Constraint: `(release_id, claim_id)` is unique.

### UserSession

One signed-in browser. Signing out sets `revoked_at`, so a copied cookie stops working (migration `0011`).

### Job

A background task (currently LLM extraction): `kind`, `status`, counts, a message, and for queue mode `claimed_by` and `heartbeat_at`. See [17 — Background jobs](17-jobs-and-observability.md).

### Team and TeamMember

A named group of people. Adding a team to a project copies its current members into `project_members`; it is not a live link.

Constraint: `(team_id, user_id)` is unique.

### OnboardingStep

A topic of the guided takeover that a person confirmed they read, tied to the release number so a newer release starts the walkthrough again.

Constraint: `(user_id, project_id, release_number, step_key)` is unique.

### ClaimComment

A reviewer's discussion note on a claim, separate from the approval note.

## 3. Relationship model

```mermaid
erDiagram
    USER ||--o{ ACKNOWLEDGEMENT : makes
    USER ||--o{ HANDOVER_RELEASE : approves
    PROJECT ||--o{ SOURCE : contains
    PROJECT ||--o{ CLAIM : contains
    PROJECT ||--|| HANDOVER : has
    SOURCE ||--o{ CHUNK : contains
    CLAIM ||--o{ EVIDENCE : cites
    CHUNK ||--o{ EVIDENCE : supports
    CLAIM ||--o{ CLAIM_VERSION : records
    CLAIM ||--o{ AUDIT_EVENT : produces
    HANDOVER ||--o{ HANDOVER_RELEASE : contains
    HANDOVER_RELEASE ||--o{ ACKNOWLEDGEMENT : receives
    PROJECT ||--o{ CONFLICT : detects
    PROJECT ||--o{ QUESTION : generates
    PROJECT ||--o{ PROJECT_MEMBER : grants
    USER ||--o{ PROJECT_MEMBER : joins
    HANDOVER_RELEASE ||--o{ HANDOVER_RELEASE_CLAIM : lists
    CLAIM ||--o{ HANDOVER_RELEASE_CLAIM : "included at a version"
    USER ||--o{ USER_SESSION : signs_in
    PROJECT ||--o{ JOB : runs
    TEAM ||--o{ TEAM_MEMBER : has
    USER ||--o{ TEAM_MEMBER : belongs
    CLAIM ||--o{ CLAIM_COMMENT : discusses
    USER ||--o{ ONBOARDING_STEP : reads
```

## 4. Integrity model

Critical historical rows are protected by SQLAlchemy event guards and by database triggers (migrations `0002` and `0010`):

- `ClaimVersion` cannot be updated/deleted.
- `AuditEvent` cannot be updated/deleted.
- `HandoverRelease` and `HandoverReleaseClaim` cannot be updated/deleted.
- `Evidence` content/identity cannot be changed and evidence cannot be deleted; verification may update only the derived `snippet_verified` flag.

A database owner can still disable triggers, so use least-privilege credentials and keep independent backups.

Claim optimistic locking uses the `version` field so concurrent updates do not silently overwrite a newer version.

## 5. Migration lifecycle

Normal upgrade:

```bash
python -m app.db upgrade
```

Check status:

```bash
python -m app.db status
```

For an old pre-Alembic database, the repository provides `adopt` and `adopt --dry-run`. It refuses unsafe schema differences instead of guessing.

Downgrade requires explicit confirmation:

```bash
python -m app.db downgrade <revision> --yes
```

Back up first because downgraded schema objects/data may be lost.


---

[← Documentation index](README.md) · [Project home](../README.md)
