# Centrelocus SecureOps

SecureOps is an internal security operations platform. It combines asset inventory, vulnerability tracking,
incident response, automated security assessments, remediation, compliance evidence and audit logging in one
application.

The platform is a modular monolith: a Flask JSON API and a Vue 3 single-page application. All figures on the
dashboard come from database records. The platform never reports a fake scan: scanner adapters report
`skipped` when their tool is not installed.

## Stack

| Layer | Technology |
| --- | --- |
| API | Python 3.12, Flask 3.1, Flask-Cors, Flask-SQLAlchemy, Flask-Migrate, WSGI via gunicorn |
| Database | PostgreSQL 16 (production), SQLite (local development and tests) |
| ORM / Migration | SQLAlchemy 2.0, Alembic |
| Auth | JWT access tokens (15 min), rotating refresh tokens, Argon2id password hashing, optional TOTP MFA |
| Jobs | Celery 5.5, Redis 7, Celery Beat |
| Frontend | Vue 3, TypeScript (~5.6), Vite 6, Pinia, Tailwind CSS 3, ECharts 5.5, Vue Router, Axios |
| Testing | pytest, vitest, jsdom, Vue Test Utils |
| Lint / Type | ESLint, Vue TSC |
| Delivery | Docker Compose, nginx 1.27 (security headers, CSP, reverse proxy to API), GitLab CI, Terraform (AWS) |
| Report generation | openpyxl (XLSX), reportlab (PDF) |
| Other | email-validator, python-dotenv, croniter |

## Repository layout

```
backend/                 Flask API
  app/common/            permissions, audit, validators, request context
  app/modules/           auth, users, assets, vulnerabilities, incidents,
                         assessments, remediation, compliance, reports,
                         notifications, audit, dashboard, settings
  app/integrations/      scanner adapters and registry
  app/tasks/             Celery worker and beat schedule
  migrations/            Alembic migrations
  tests/                 pytest suite
frontend/                Vue 3 application
  src/views/             all application pages
  src/components/        reusable UI components
  src/stores/            Pinia stores
  src/services/          API client and endpoint modules
  src/tests/             Vitest tests
infrastructure/terraform AWS network, database, cache, ECS and ALB
docs/                    architecture, security, API, operations, testing
```

## Quick start with Docker

1. `cp .env.example .env`
2. Change `SECRET_KEY`, `POSTGRES_PASSWORD`, and set `SEED_ON_START=1` for a demonstration database.
3. `docker compose up -d --build`
4. Open `http://localhost:8080`.

The backend container applies Alembic migrations at start. The worker and scheduler start with the stack.
The frontend container serves the built SPA; nginx in the container proxies `/api` to the backend for
development convenience, and the production ALB routes `/api/*` directly to the backend service.

## Local development

Backend:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
flask --app run.py db upgrade
flask --app run.py seed --reset
flask --app run.py run --host 0.0.0.0 --port 5000
```

Frontend (second terminal):

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `http://localhost:5000`.

## Demonstration accounts

`flask --app run.py seed --reset` creates these accounts. The password is `SecureOps!2026` for all of them.

| Email | Role |
| --- | --- |
| superadmin@centrelocus.com | Super Administrator |
| security.admin@centrelocus.com | Security Administrator |
| analyst@centrelocus.com | Security Analyst |
| engineer@centrelocus.com | Security Engineer |
| developer@centrelocus.com | Developer |
| auditor@centrelocus.com | Auditor |
| management@centrelocus.com | Management |

These credentials are for local demonstration only. Do not seed a production database with them.

## Tests

```bash
cd backend && python -m pytest -q        # 33 API and service tests
cd frontend && npm test                  # 12 Vitest tests
cd frontend && npm run build             # type-check and production build
```

Backend tests use an in-memory SQLite database and a fake scanner adapter. They cover authentication,
lockout, refresh rotation, RBAC, assets, vulnerabilities, incidents, assessments, audit tampering detection,
compliance evidence, report export and upload rejection.

## Configuration

All configuration is read from environment variables. See `.env.example` for the full list.

Important values:

- `SECRET_KEY` — signs JWT tokens and audit checkpoints. Use a long random value.
- `DATABASE_URL` — `postgresql+psycopg2://user:password@host:5432/db` or a SQLite URL.
- `USE_CELERY=1` with `REDIS_URL` — run assessments on Celery workers. Without it, a background thread runs jobs.
- `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` — token lifetimes.
- `SLA_CRITICAL_DAYS`, `SLA_HIGH_DAYS`, `SLA_MEDIUM_DAYS`, `SLA_LOW_DAYS`, `SLA_INFO_DAYS` — remediation SLAs.
- `MAX_UPLOAD_BYTES` — maximum attachment or evidence size.

## Security notes

- Passwords are hashed with Argon2id. Failed logins lock an account temporarily.
- Refresh tokens rotate on every use. Reuse of an old token revokes the token family.
- Permissions are checked on the server for every protected route. Hiding a button is not access control.
- Audit entries are hash chained and a signed checkpoint can be created. `GET /api/v1/audit-logs/verify`
  reports a broken chain instead of hiding it.
- The assessment engine runs active checks only against registered, authorized asset targets. HTTP checks are
  non-destructive. External scanners are used only when the binary or service is available.
- Report and evidence downloads require authentication and permission.

## Deliberate limits

- Compliance pages track control status and evidence. They do not certify compliance.
- Email notification delivery needs SMTP settings. Without them, delivery is skipped and logged.
- PDF reports show the first 800 rows. CSV and XLSX exports include up to 5,000 rows per report.
- Terraform is provided for a single AWS production environment. Review and pin the state backend before use.

## Further documentation

- [Architecture](docs/architecture.md)
- [Security model](docs/security.md)
- [API guide](docs/api.md)
- [Operations](docs/operations.md)
- [Testing](docs/testing.md)
- [Compliance evidence](docs/compliance.md)

## Platform features

| Feature | What it does |
| --- | --- |
| Security dashboard | Aggregated security metrics — open findings by severity, incident counts, remediation progress, asset posture and time-series trends. Every figure is computed from database records, never hardcoded. |
| Asset inventory | Register and track ten asset types (web/mobile applications, REST APIs, backend services, databases, cloud resources, servers, containers, domains, source repositories, third-party integrations) with owner, environment, criticality, technology stack, security status and asset dependency relationships. |
| Vulnerability management | Manual and scanner-sourced findings with CVSS scoring, severity-based SLA due dates, fingerprint de-duplication, evidence attachments (notes and files with SHA-256), and a full lifecycle from `open` to `resolved` / `false_positive` / `accepted_risk`. |
| Incident response | Ten incident categories with a status-machine lifecycle, automatic SLA deadlines, response checklists, assignment, escalation, a complete timeline, internal comments and file attachments. |
| Automated security assessments | Define reusable, safe-by-default check profiles and run them on demand or on schedule (once, daily, weekly, monthly, cron). Built-in HTTP checks run without external tools; ZAP, Semgrep, Trivy, Gitleaks and Checkov adapters execute only when their tool is installed or a service URL is configured — otherwise they report a clearly labeled `skipped` result, never fake output. |
| Remediation tracking | Tasks auto-linked to vulnerabilities with assignment, due dates, submitted fix evidence, approve/reject verification and automatic overdue flagging by the background scheduler. |
| Notifications | In-app notifications to specific users or to everyone holding a permission, per-user channel preferences, and optional SMTP email that is skipped and logged when unconfigured. |
| Compliance evidence | Compliance frameworks, controls and control status with evidence uploads (size-limited), an evidence review workflow and review history. The pages track status and evidence; they do not certify compliance. |
| Reports and analytics | PDF, CSV and XLSX report generation plus an analytics endpoint; every download requires authentication and the export permission. |
| Audit logging | Tamper-evident audit trail: every mutation writes a hash-chained entry, `GET /audit-logs/verify` reports broken chains, and signed checkpoints pin the head. |
| Access control | JWT access tokens with rotating refresh tokens, Argon2id password hashing, optional TOTP MFA, account lockout, session revocation, password reset flows, and a 48-permission RBAC catalog with seven built-in roles. |
| Integrations and settings | Configure external tool integrations with a test endpoint, browse the live adapter availability catalog, and manage security policies and system information. |

## How it works

### Layers

```
Browser (Vue 3 SPA)
    |
    | HTTPS, JSON + bearer token
    v
nginx / ALB
    |
    v
Flask JSON API  ----->  PostgreSQL
    |
    +---->  Redis  ---->  Celery workers (assessments)
                 +--->  Celery Beat (schedules, overdue escalation)
```

Every API request flows through the same pipeline:

1. **Request context middleware** — request id, client IP and rate limiting.
2. **Authentication** — the bearer access token is verified; on expiry the frontend HTTP client
   transparently refreshes and retries once with the new token.
3. **Authorization** — a `@require_permissions` decorator guards every protected route.
   Hiding a UI element is a convenience, not a control.
4. **Validation** — declarative validators return HTTP 422 with per-field errors.
5. **Service layer** — business rules and state-machine transitions.
6. **Audit writer** — every mutation appends a hash-chained audit entry.

### Authentication lifecycle

- Login verifies the Argon2id hash; repeated failures lock the account temporarily.
- The server issues a short-lived JWT access token and a rotating refresh token.
- Refresh tokens rotate on every use; reusing an old token revokes the whole token family.
- Users can list and revoke sessions, enable/verify/disable TOTP MFA, and change their password
  (which revokes their other sessions).
- Forgot-password endpoints always return a generic success message and only send the reset link
  by email when SMTP is configured.

### Background processing

| Job | Runner | Frequency |
| --- | --- | --- |
| Run assessment jobs | Celery worker (`assessments` queue), or an in-process thread when `USE_CELERY=0` | on dispatch |
| Create jobs for due scheduled assessments | Celery Beat | every 5 minutes |
| Flag overdue remediation tasks and notify | Celery Beat | every hour |

## Core workflows

### Vulnerability lifecycle

```
open → validated → assigned → in_progress → pending_verification → resolved | false_positive | accepted_risk
```

- A finding is created manually (`vulnerabilities.create`) or automatically when an assessment check
  fails. When a CVSS score is provided without a severity, the severity is derived from the score, and
  the due date is computed from the configured SLA days for that severity.
- `POST /vulnerabilities/<id>/validate` confirms a finding with notes. `POST .../assign` sets the
  assignee and optionally an earlier due date and can auto-create a linked remediation task.
- `POST .../resolve` and `POST .../verify` close the finding after verification; `POST
  .../false-positive` and `POST .../accept-risk` close it and require a written reason.
- Findings are de-duplicated by fingerprint (asset + title + component); a repeated scan updates the
  existing finding instead of creating a duplicate.
- `is_overdue` is a computed flag: past due date while the finding is not in a closed state.
- Evidence can be attached as notes or files; files are size-limited, stored out of the repository,
  and checksummed with SHA-256.

### Incident response workflow

```
registered → triaged → assigned → investigating → contained → eradicating → recovering → verification → closed
```

Transitions follow the enforced forward map defined in `backend/app/modules/incidents/models.py`
(`closed` may reopen to `investigating`). A new incident enters as `registered`:

- Registration computes the SLA deadline from severity (4 hours for critical, 24 for high, 72 for
  medium, 168 for low/informational), seeds the six-item response checklist, and notifies everyone
  with `incidents.read`.
- Assignment, escalation and status changes are validated against the transition map.
- Every status change, comment and attachment is written to the incident timeline with the actor and
  the previous/new state, so the full response history is reconstructable.

### Automated assessment pipeline

1. **Create** an assessment: target asset, check categories (or a reusable profile), schedule,
   safe mode and an optional approval gate.
2. **Dispatch** — a manual run, or the Beat scheduler creating a job for a due schedule.
3. **Approve** — when `requires_approval` is set, the job waits in `awaiting_approval` until a user
   with `security_checks.approve` signs it off.
4. **Execute** — the worker loads the adapters for the selected categories and runs only those checks.
   Built-in checks (security headers, TLS, API authentication, exposed configuration) run without
   external tools; ZAP, Semgrep, Trivy, Gitleaks and Checkov run only when the binary or service URL
   is available.
5. **Store results** — each check result is recorded as `passed | failed | error | skipped`. An
   unavailable external tool produces a labeled `skipped` result, never simulated output.
6. **Follow-up** — failed checks create or update de-duplicated vulnerabilities, refresh asset risk
   fields and notify stakeholders.

### Remediation loop

```
open → assigned → in_progress → pending_verification → completed | rejected
```

- Creating or assigning a task notifies the assignee. Submitting implementation evidence moves the
  task to `pending_verification` and mirrors that status onto the parent vulnerability.
- A verifier with `remediation.verify` approves (task → `completed`) or rejects (task → `rejected`,
  parent vulnerability back to `in_progress`).
- Hourly, Celery Beat flags tasks past their due date, notifies the verifier and the assignee, and
  writes an audit entry.

### Compliance evidence flow

Framework → controls → control status updates → evidence upload (size-limited, SHA-256) → reviewer
approves or rejects → review history. Evidence downloads require authentication and the compliance
permission.

## Roles — what users can do

Seven built-in roles map to a catalog of 48 fine-grained permissions
(`backend/app/common/permissions/catalog.py`); administrators can create custom roles in the UI.
Permissions are enforced on the server for every protected route.

| Role | What they can do in the application |
| --- | --- |
| **Super Admin** | Everything: all 48 permissions, including role management, audit export, integrations and system settings. |
| **Security Admin** | Runs the program: manage users (create/update/deactivate), assets (including retirement), the full vulnerability and incident lifecycle, approve disruptive assessments, manage compliance and integrations, manage settings, and read audit logs. |
| **Security Analyst** | Day-to-day triage: register and update assets, create/validate/assign/verify vulnerabilities, create, execute and schedule assessments (without approval rights), manage incidents including escalation and closure, create and verify remediation tasks, export reports, view integrations. |
| **Security Engineer** | Technical ownership: execute assessments, read findings, submit fixes for assigned vulnerabilities and remediation tasks, update and comment on incidents, view compliance status and reports. |
| **Developer** | Application ownership: view the dashboard and asset inventory, see findings against their code and submit remediation, comment on incidents, follow their own tasks and reports. |
| **Auditor** | Read-only visibility across the estate — dashboard, assets, vulnerabilities, incidents, assessments, remediation, compliance and reports — plus audit log read and export. No write permission anywhere. |
| **Management** | Read-only posture: dashboard, open vulnerabilities, incidents, assessment and remediation progress, compliance status and reports. No audit log access and no changes. |

Representative permissions: `assets.delete` (retire assets), `vulnerabilities.verify` (close
findings), `security_checks.approve` (approve disruptive scans), `remediation.verify` (approve
fixes), `compliance.manage`, `audit_logs.export`.

## API surface

All endpoints live under `/api/v1` (plus `GET /healthz` for containers). The complete per-endpoint
reference, with filters and error semantics, is in [docs/api.md](docs/api.md). The module layout:

| Module | Endpoints |
| --- | --- |
| `auth` | `login`, `refresh`, `logout`, `me` (GET/PATCH), `change-password`, `sessions`, `mfa/setup` / `mfa/verify` / `mfa/disable`, `forgot-password`, `reset-password` |
| `users` | list/create, read/patch, `activate`, `deactivate`, `reset-password`, role and permission catalogs |
| `roles` | list/create, patch permissions |
| `assets` | list/create, read/patch/delete, `filter-options` |
| `vulnerabilities` | list/create, read/patch, `validate`, `assign`, `verify`, `resolve`, `false-positive`, `accept-risk`, `evidence`, `comments` |
| `incidents` | list/create, read/patch, `transition`, `timeline`, attachment upload and download |
| `assessments` | list/create, read/patch/delete, `run`, job list/read/`approve`/`cancel`, `adapters/catalog` |
| `remediation` | list, read/patch, `verify`, `comments` |
| `compliance` | `summary`, controls list/patch, evidence upload/`review`/download |
| `reports` | list, create, `download`, `analytics` |
| `notifications` | list, `read`, `read-all`, preferences GET/PUT |
| `audit` | list, `verify`, `checkpoint`, `export` |
| `dashboard` | `overview`, `trends`, `posture`, `filter-options` |
| `settings` | integrations list/patch/`test`, `adapters`, policies, `system` |

List endpoints accept `page`, `per_page`, `search`, `sort` plus domain filters (severity, status,
asset, assignee, date ranges, overdue, and more). Validation errors return HTTP 422 with per-field
errors; missing permission returns HTTP 403; unknown resources return HTTP 404.

## Data model

UUID primary keys throughout; the schema is managed exclusively by Alembic migrations and every
entity is registered in `backend/app/models.py`.

| Domain | Tables |
| --- | --- |
| Identity and RBAC | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `refresh_tokens`, `password_reset_tokens` |
| Inventory | `assets`, `asset_relationships` |
| Findings | `vulnerabilities`, `vulnerability_evidence` |
| Incidents | `incidents`, `incident_timeline`, `incident_comments`, `incident_attachments` |
| Assessments | `assessments`, `assessment_profiles`, `assessment_jobs`, `assessment_results` |
| Remediation | `remediation_tasks`, `remediation_comments` |
| Collaboration | `notifications`, `notification_preferences` |
| Compliance | `compliance_frameworks`, `compliance_controls`, `compliance_evidence`, `compliance_assessments` |
| Platform | `integrations`, `reports`, `security_policies`, `audit_logs` |
