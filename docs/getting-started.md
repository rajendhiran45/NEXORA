# Getting started

## Prerequisites

Use a Python version compatible with the pinned `requirements.txt`. The project was tested with Python 3.14. MySQL is the default database. SQLite is available for local development. Redis is needed for the Celery worker. MySQL client builds may require your operating system's MySQL development headers and a C compiler.

## Install

From the repository root, create and activate a virtual environment, then install dependencies.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell use `.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env`. Use `python` from the activated environment for all commands.

## Configure

Edit `.env` locally. Do not commit it or share its contents.

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Unique secret for Django signing. Replace the example value. |
| `DJANGO_DEBUG` | `True` for local development only. Use `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames, without URL schemes. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | MySQL database and application credentials. |
| `DB_HOST`, `DB_PORT` | MySQL server address and port. |
| `DB_ENGINE` | Set to `sqlite` for SQLite. Otherwise MySQL is used. |
| `SQLITE_PATH` | Optional SQLite database path. |
| `CELERY_BROKER_URL` | Redis URL, normally `redis://127.0.0.1:6379/0` locally. |
| `GEMINI_API_KEY` | Optional Gemini API key for the assistant. |
| `GEMINI_MODEL` | Model available to your Gemini account. |

Generate a secret locally with `python -c "import secrets; print(secrets.token_urlsafe(50))"`. Supply a dedicated least-privilege MySQL user and an empty database with `utf8mb4` support. Keep passwords out of shell history. For a SQLite trial, uncomment `DB_ENGINE=sqlite` in `.env`.

## Initialize and run

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py check
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`. The welcome screen links to sign-in and business registration. Registration creates an owner and first branch. A superuser is the developer account for cross-business troubleshooting.

## Background worker

Start Redis according to your operating system's installation, then run in a second activated terminal

```bash
celery -A config worker -l info
```

Low-stock notification tasks run after relevant stock changes commit. The worker is not required to render pages, but queued tasks need a working broker and worker.

## Optional sample data

Use a disposable development database. The seed commands can create businesses and accounts. Inspect help first

```bash
python manage.py help seed_nexora_demo
python manage.py seed_nexora_demo
python manage.py seed_nexora_samples
```

The demo accounts created by these commands may have unusable passwords. Set a password locally with `python manage.py changepassword USERNAME` if needed. `seed_arena_fire_samples` adds labeled samples to an existing Arena Fire Tamil business and requires `--credentials-dir` pointing to a private directory. Read its help and review the target database before running. Keep generated credentials private. Do not run seed commands against production casually.
