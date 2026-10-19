# Architecture

## Shape

SecureOps is a modular monolith. One Flask application exposes a versioned JSON API. One Vue application
consumes it. This keeps transactions and audit writes simple while the code stays split by domain.

```
Browser (Vue 3 SPA)
    |
    | HTTPS, JSON + bearer token
    v
nginx / ALB
    |
    v
Flask API  -----> PostgreSQL
    |                  |
    |                  +-- audit entries (hash chained)
    |
    +----> Redis -----> Celery worker (assessments)
                   -----> Celery Beat (schedules, overdue tasks)
```

## Backend modules

Each module under `backend/app/modules` owns its models, routes and service logic:

| Module | Responsibility |
| --- | --- |
| `auth` | Login, refresh rotation, logout, sessions, TOTP, password reset |
| `users` | Employees, roles, permissions, activation |
| `assets` | Asset inventory and ownership |
| `vulnerabilities` | Finding lifecycle, CVSS, SLA dates, comments |
| `incidents` | Incident lifecycle, timeline, attachments |
| `assessments` | Assessment definitions, jobs, findings, adapters |
| `remediation` | Tasks, assignment, verification, overdue escalation |
| `compliance` | Frameworks, controls, evidence, review history |
| `reports` | PDF, CSV and XLSX generation |
| `notifications` | In-app notifications and preferences |
| `audit` | Audit log query, export, chain verification |
| `dashboard` | Aggregated posture, trends and filters |
| `settings` | Integrations, security policies, system information |

Cross-cutting code lives in `app/common`:

- `permissions/` — permission catalog and `@require_permissions` decorator.
- `utilities/audit.py` — append-only audit writer, chain verification and checkpoint.
- `validators/` — declarative request validation.
- `request_context.py` — request id, client IP, rate limiting.

## Database rules

- Primary keys are UUID strings. This works on both SQLite and PostgreSQL.
- Timestamps are stored in UTC. SQLite returns naive datetimes, so read helpers normalize them.
- JSON columns hold flexible structures such as adapter configuration and audit state.
- Alembic migrations are the only schema change path. The container runs `flask db upgrade` at start.

## Assessment flow

1. A user creates an assessment with a type, adapter, schedule and authorized target.
2. `dispatch()` sends the job to Celery when `USE_CELERY=1`. Otherwise a background thread runs it. In tests
   the job is deferred.
3. `execute_job()` loads the adapter, runs only checks that match the assessment type, and stores results.
4. Findings are de-duplicated by a fingerprint per asset and check. Repeated runs update the existing finding.
5. Asset risk fields and notifications are refreshed from the stored results.

Adapters:

- Built-in HTTP header, TLS, API authentication and exposed configuration checks run without external tools.
- ZAP, Semgrep, Trivy, Gitleaks and Checkov adapters run only when the tool is installed or a service URL is
  configured. Otherwise they return a clearly labeled `skipped` result.

## Audit integrity

Every audit entry stores `prev_hash` and `entry_hash`. The entry UUID is generated before hashing, so the hash
is stable. The hash covers the timestamp, actor, action, resource, request id, outcome, state changes and the
previous hash.

`verify_audit_chain()` recomputes every hash in order. `audit_checkpoint()` signs the current head hash with
`SECRET_KEY`. A modified row breaks verification at that entry.

## Frontend structure

- `src/services/http.ts` — Axios client with bearer token and one refresh retry per request. Refresh tokens
  rotate, so the new pair is stored immediately.
- `src/stores/auth.ts` — current user, permissions and `can()` checks. Server-side decorators remain the real
  control.
- `src/router/index.ts` — route meta permissions. The guard redirects unauthenticated users and blocks routes
  without permission.
- `src/views/` — pages grouped by domain.
- `src/components/` — tables, badges, modals, pagination, charts and form controls.

## Non-goals

- No microservices.
- No client-side trust of permissions.
- No simulated scanner output.
- No self-certification of compliance.
