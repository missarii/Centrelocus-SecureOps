# Security model

## Authentication

- Passwords are hashed with Argon2id.
- Access tokens are signed JWTs with a short lifetime (default 15 minutes).
- Refresh tokens are stored hashed, rotate on every use, and are grouped by a token family.
- Reuse of a rotated refresh token revokes the family.
- Five failed logins lock the account for 15 minutes by default. Both values are configurable.
- TOTP is optional per user. Setup returns a secret and an `otpauth://` URI. Verification enables MFA.
- Password reset uses a single-use token with a short lifetime. The API never returns the token to a browser
  in production; mail delivery needs SMTP configuration.
- Password change and reset revoke existing refresh tokens.

## Authorization

The permission catalog is server-owned. Every protected route declares required permissions, for example:

```python
@bp.post("/assets")
@require_permissions("assets.create")
def create_asset():
    ...
```

The seeded roles are Super Administrator, Security Administrator, Security Analyst, Security Engineer,
Developer, Auditor and Management. Each role maps to explicit permissions. Custom roles can be created with
any subset of the catalog. System roles have fixed permissions.

The frontend hides actions the user cannot perform, but this is only user experience. The server rejects
requests without the permission, including direct API calls.

## Request protections

- A per-request rate limit uses client IP and route (default 300 requests per minute).
- CORS allows only configured origins.
- Uploads are limited by size and extension. Stored names are generated; original names are kept as metadata.
- Error responses do not include stack traces in production.
- Logs include request id and actor where available.

## Audit log

- Audit entries are append-only at the application level.
- Entries are hash chained. A signed checkpoint covers the latest hash.
- Export is permission controlled and written to the audit log itself.
- Verification reports the first broken entry. It does not silently repair the chain.

## Secrets

- `SECRET_KEY`, database passwords, SMTP credentials and scanner tokens come from environment variables or a
  secrets manager.
- The integrations page redacts credential-looking configuration keys. Real secrets are read from the worker
  environment.
- Do not commit a populated `.env` file.

## Assessment safety

- An assessment can only target registered assets marked as authorized for scanning.
- The built-in checks are non-destructive: GET/HEAD requests, TLS handshake inspection and response header
  analysis.
- External scanners run only when installed or explicitly configured. Their absence is reported as `skipped`.
- Active scanning of third-party systems without written authorization is out of scope.

## Deployment hardening checklist

- Use HTTPS with a valid certificate. The Terraform module supports an ACM certificate.
- Set a unique `SECRET_KEY` and strong database credentials.
- Restrict database and Redis security groups to application tasks only.
- Enable RDS backups, encryption and deletion protection (defaults in Terraform).
- Keep `SEED_ON_START=0` in production.
- Rotate scanner and SMTP credentials on a schedule.
- Monitor audit chain verification and failed login counts.
