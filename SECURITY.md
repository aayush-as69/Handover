# Security

Handover holds project knowledge that may be confidential, so security reports are welcome.

## Reporting a problem

Please do not post exploit details in a public issue.

1. If the repository's **Security** tab offers "Report a vulnerability", use that. It is private.
2. Otherwise open a [GitHub issue](https://github.com/aayush-as69/Handover/issues/new) titled "Security: please contact me" with no technical detail, and the maintainer will arrange a private channel.

This is a small project maintained on a best-effort basis. There is no response-time guarantee.

## What has and has not been checked

- The access rules, redaction, immutable releases and login protections are covered by the automated test suite, which runs on every push (SQLite and PostgreSQL) in [CI](.github/workflows/ci.yml).
- Locked runtime dependencies are audited with `pip-audit` in the same workflow.
- There has been **no independent security audit or penetration test**.
- What is enforced, and the known gaps, are written down in [docs/07-security.md](docs/07-security.md) and [docs/13-limitations-roadmap.md](docs/13-limitations-roadmap.md).
