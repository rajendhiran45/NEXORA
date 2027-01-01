# Railway deployment

Railway is a convenient starting point for NEXORA because it can run the Django web service, MySQL, Redis and a Celery worker in one project. Its usage-based charges depend on actual resources. Review [current pricing](https://railway.com/pricing) and set a spending limit before creating paid services. This repository has not been deployed to a Railway account automatically.

## Services

1. Create a Railway project and add MySQL and Redis services. Keep their networking private.
2. Add a web service from a **sanitized** repository or deployment bundle. The included `Dockerfile` builds the application and serves it with Gunicorn and WhiteNoise.
3. Set the web service's pre-deploy command to `python manage.py migrate --noinput` and healthcheck path to `/healthz/` in service settings. The healthcheck tests the database connection.
4. Add a worker service from the same source and image. Override its start command with `celery -A config worker -l info`. Do not set a public domain for the worker.
5. Set service variables on both the web and worker services. Use Railway reference variables for the private MySQL and Redis addresses and credentials.
6. Generate a public domain for the web service. Railway exposes it through HTTPS. The app recognizes `RAILWAY_PUBLIC_DOMAIN` automatically. Add any custom domain to `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.

## Variables

Set these in the provider's secret configuration, never in source control.

| Variable | Value |
| --- | --- |
| `DJANGO_SECRET_KEY` | A newly generated random secret, identical on web and worker |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_TRUST_PROXY_SSL` | `True` when behind Railway's trusted HTTPS proxy |
| `DJANGO_ALLOWED_HOSTS` | Any custom hostnames, comma separated. Railway domain is added automatically. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Custom HTTPS origins, comma separated |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Reference MySQL's `MYSQLDATABASE`, `MYSQLUSER`, `MYSQLPASSWORD` |
| `DB_HOST`, `DB_PORT` | Reference MySQL's `MYSQLHOST` and `MYSQLPORT` |
| `CELERY_BROKER_URL` | Reference Redis's `REDIS_URL` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional, for the assistant |

For example, if the service is named `MySQL`, Railway reference syntax is `${{MySQL.MYSQLHOST}}`. Use the actual service names in your project. Do not set `DB_ENGINE=sqlite` in production. Choose a unique secret using `python -c "import secrets; print(secrets.token_urlsafe(50))"` locally.

## Data and release safety

A new cloud database is empty. Create a developer account with `python manage.py createsuperuser` in the deployed service's shell, then register a business. Importing existing local data is a separate migration requiring a reviewed backup and secure transfer. Do not upload `.env`, database dumps or `.nexora-sample-credentials-*` files. The ignore files exclude these from container and CLI uploads, but check the repository contents before pushing.

Test login, role boundaries, billing, purchase approval, PDF downloads and worker notifications on a staging environment. Configure backups, restore testing, monitoring and spend alerts before handling real data. Keep MySQL and Redis private. See [operations](operations.md) for the production checklist.

Railway's configuration-as-code support is changing. Configure the pre-deploy command and healthcheck in the service settings for a new project. Consult [Railway pre-deploy commands](https://docs.railway.com/deployments/pre-deploy-command) and [healthchecks](https://docs.railway.com/deployments/healthchecks) for current instructions.
