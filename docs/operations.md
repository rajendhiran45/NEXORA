# Operations and security

## Deployment checklist

1. Provision a supported Python environment, MySQL with `utf8mb4`, Redis and a private application configuration. Install the pinned requirements.
2. Set a new high-entropy `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False` and the correct `DJANGO_ALLOWED_HOSTS`. Configure HTTPS and trusted proxy settings for your environment. Secure cookies require HTTPS.
3. Back up the database and test restoration before applying migrations. Run `python manage.py migrate` and `python manage.py check --deploy`.
4. Run `python manage.py collectstatic --noinput`. Serve static files through your web server or static hosting. Use a production WSGI server with `config.wsgi:application`. `runserver` is for development.
5. Run Celery workers with `celery -A config worker -l info`. Monitor the broker, worker health, failed tasks, application logs and database capacity.
6. Verify role boundaries, invoice downloads, partial receipts, approvals and notification delivery in a staging environment. Configure monitoring and a rollback plan before exposing the service.

The project does not include a production WSGI server or infrastructure configuration. Review Django's deployment checks and configure your hosting platform accordingly. Keep MySQL for production concurrency and row locking. SQLite is suitable for local trials and tests.

## Access and secrets

- Keep `.env`, database backups, API keys and generated sample credential files private. Rotate any exposed secret immediately.
- Restrict developer superuser accounts. Owners manage their own business and team. Managers are limited to assigned branches. Employee billing resolves the assigned branch server-side.
- Store passwords with Django's password hashing. Existing passwords cannot be recovered. Reset them through the authorized workflow.
- Use HTTPS, secure cookies and appropriate CSRF trusted origins for your deployment. Configure rate limiting, monitoring and session policies at the hosting layer as needed.
- Avoid sending real business data to Gemini until you have reviewed your organization's privacy and retention requirements. The assistant sends the question and selected context to the external service.
- Audit records include business events and request method, path and status. Review access and retention. Avoid embedding secrets in URLs.

## Backups and recovery

Schedule encrypted database backups and restrict access to them. Back up configuration and deployment artifacts separately using a secret manager. Test restoration into an isolated environment. Record the migration version and application release associated with each backup. Back up before schema changes and verify that rollback procedures account for data written after deployment.

## Maintenance

```bash
python manage.py showmigrations
python manage.py check
python manage.py makemigrations --check --dry-run
```

`python manage.py backfill_receipt_expenses` previews historical receipts without linked expenses. Review the output and possible manually recorded duplicates. Use `--apply` only after a backup and review. The command links expenses with payment marked not specified and skips matching manual references.

## Operational limits

Supplier approvals and receipt entries are internal records. NEXORA has no supplier messaging, invoice authenticity check, bank connection or payment execution. A recorded payment method does not prove settlement. Profit reports use current cost estimates. A production accounting deployment should add historical cost valuation and reconcile tax and payment treatment with the business's accounting rules.
