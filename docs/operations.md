# Operations

## Environments

| Environment | Database | Jobs | Use |
| --- | --- | --- | --- |
| Development | SQLite | Background thread | Local work |
| Test | In-memory SQLite | Deferred | Automated tests |
| Production | PostgreSQL | Celery + Redis | Real deployments |

## Start and stop

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
docker compose down            # keeps volumes
docker compose down -v         # deletes database and uploads
```

## Migrations

The backend container runs `flask --app run.py db upgrade` before gunicorn starts. To create a migration after
a model change:

```bash
cd backend
flask --app run.py db migrate -m "describe change"
flask --app run.py db upgrade
```

Review generated migrations before applying them in production. The initial migration is
`migrations/versions/979767ec9d41_initial_secureops_schema.py`.

## Seed data

```bash
cd backend
flask --app run.py seed --reset
```

`--reset` removes existing demonstration records. Never run it against production data.

## Background jobs

With `USE_CELERY=1`:

- `worker` consumes the `assessments` queue.
- `scheduler` runs Celery Beat every 5 minutes for due assessments and hourly for overdue remediation.

Without Celery, assessments run in a local thread. This is intended for development only.

Check queue health:

```bash
docker compose exec redis redis-cli ping
docker compose logs -f worker scheduler
```

## Health and monitoring

- `GET /healthz` returns process health for the load balancer.
- Container health checks use the same endpoint.
- Logs go to stdout in containers and to `backend/instance/logs/secureops.log` in local runs.
- Review `GET /api/v1/audit-logs/verify` after upgrades. A broken chain is a security incident.
- Watch failed login counts, overdue remediation tasks and assessment job failures on the dashboard.

## Backups

- Database: use managed PostgreSQL snapshots (Terraform sets 14-day retention). Test restore regularly.
- Uploads and reports: volumes `uploads`, `reports` and `logs` in Compose. Back them up with the database.
- Configuration: keep `.env` in a secrets manager, not in git.

## Upgrades

1. Back up the database.
2. Pull the new images or source.
3. Run migrations.
4. Start the new backend, worker and frontend.
5. Check `/healthz`, log in, open the dashboard and verify the audit chain.

## Incidents in the platform itself

- If the audit chain is broken, preserve the database and logs before any repair.
- If a scanner adapter fails, jobs show the error and findings are not created from partial output.
- If Redis is down, assessment dispatch falls back to a local thread and logs the failure. Fix Redis, then
  requeue failed jobs.

## Scaling notes

- The API is stateless apart from the database. Run several gunicorn workers or ECS tasks.
- Only one Celery Beat instance should run.
- Increase worker concurrency carefully; each external scanner consumes memory.
- Move uploads and reports to object storage before running many tasks with large files.
