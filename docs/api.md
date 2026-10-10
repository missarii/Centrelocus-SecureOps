# API guide

Base path: `/api/v1`. Responses use JSON with a `data` field and usually a `message`. List endpoints return
`data`, `meta` (page, per_page, total, pages) and sometimes extra counts.

Authentication: send `Authorization: Bearer <access_token>`.

## Auth

| Method | Path | Permission | Notes |
| --- | --- | --- | --- |
| POST | `/auth/login` | public | `email`, `password`, optional `totp`; returns tokens and user |
| POST | `/auth/refresh` | public | Rotating refresh token |
| POST | `/auth/logout` | authenticated | Revokes the refresh token |
| GET | `/auth/me` | authenticated | User, roles and permissions |
| PATCH | `/auth/me` | authenticated | Profile fields |
| POST | `/auth/change-password` | authenticated | Revokes other sessions |
| GET | `/auth/sessions` | authenticated | Active refresh sessions |
| DELETE | `/auth/sessions/<id>` | authenticated | Revoke one session |
| POST | `/auth/mfa/setup` | authenticated | Returns TOTP secret and URI |
| POST | `/auth/mfa/verify` | authenticated | Enable MFA with a code |
| POST | `/auth/mfa/disable` | authenticated | Requires password and code |
| POST | `/auth/forgot-password` | public | Always returns a generic success message |
| POST | `/auth/reset-password` | public | Token and new password |

## Core resources

| Resource | Endpoints |
| --- | --- |
| Assets | `GET/POST /assets`, `GET/PATCH/DELETE /assets/<id>`, `GET /assets/filter-options` |
| Vulnerabilities | `GET/POST /vulnerabilities`, `GET/PATCH /vulnerabilities/<id>`, `POST /vulnerabilities/<id>/transition`, `POST /vulnerabilities/<id>/comments` |
| Incidents | `GET/POST /incidents`, `GET/PATCH /incidents/<id>`, `POST /incidents/<id>/transition`, `POST /incidents/<id>/timeline`, `POST /incidents/<id>/attachments`, `GET /incidents/attachments/<id>/download` |
| Assessments | `GET/POST /assessments`, `GET/PATCH/DELETE /assessments/<id>`, `POST /assessments/<id>/run`, `GET /assessments/jobs`, `GET /assessments/jobs/<id>`, `POST /assessments/jobs/<id>/approve`, `POST /assessments/jobs/<id>/cancel`, `GET /assessments/adapters/catalog` |
| Remediation | `GET /remediation`, `GET/PATCH /remediation/<id>`, `POST /remediation/<id>/verify`, `POST /remediation/<id>/comments` |
| Compliance | `GET /compliance/summary`, `GET /compliance/controls`, `GET/PATCH /compliance/controls/<id>`, `POST /compliance/controls/<id>/evidence`, `POST /compliance/evidence/<id>/review`, `GET /compliance/evidence/<id>/download` |
| Reports | `GET /reports`, `POST /reports`, `GET /reports/<id>/download`, `GET /reports/analytics` |
| Notifications | `GET /notifications`, `POST /notifications/<id>/read`, `POST /notifications/read-all`, `GET/PUT /notifications/preferences` |
| Audit | `GET /audit-logs`, `GET /audit-logs/verify`, `POST /audit-logs/checkpoint`, `GET /audit-logs/export` |
| Dashboard | `GET /dashboard/overview`, `GET /dashboard/trends`, `GET /dashboard/posture`, `GET /dashboard/filter-options` |
| Users | `GET/POST /users`, `GET/PATCH /users/<id>`, `POST /users/<id>/activate`, `POST /users/<id>/deactivate`, `POST /users/<id>/reset-password`, `GET /users/roles`, `GET /users/permissions` |
| Roles | `GET/POST /roles`, `PATCH /roles/<id>` |
| Settings | `GET /settings/integrations`, `PATCH /settings/integrations/<id>`, `POST /settings/integrations/<id>/test`, `GET /settings/adapters`, `GET /settings/policies`, `PATCH /settings/policies/<id>`, `GET /settings/system` |

Health check: `GET /healthz` (outside `/api/v1`).

## Filters

Most list endpoints accept `page`, `per_page`, `search` and `sort`. Domain filters include:

- Assets: `asset_type`, `environment`, `criticality`, `owner_id`, `is_active`, `authorized_for_scanning`.
- Vulnerabilities: `severity`, `status`, `asset_id`, `application`, `assigned_to`, `overdue`.
- Incidents: `severity`, `status`, `category`, `assigned_to`, `date_from`, `date_to`.
- Audit: `action`, `resource_type`, `outcome`, `actor_id`, `date_from`, `date_to`.
- Reports: `report_type`, `status`.

## Errors

Validation failure returns HTTP 422 with `errors` keyed by field. Permission failure returns HTTP 403.
Unknown resources return HTTP 404. Rate limit returns HTTP 429 with `Retry-After` when available.

## Example

```bash
TOKEN=$(curl -s -X POST http://localhost:5000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"analyst@centrelocus.com","password":"SecureOps!2026"}' \
  | jq -r '.data.tokens.access_token')

curl -s http://localhost:5000/api/v1/dashboard/overview -H "Authorization: Bearer $TOKEN" | jq '.data.statistics'
```
