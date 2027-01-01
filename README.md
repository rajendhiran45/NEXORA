# NEXORA

**AI-Powered Business Operations & Intelligence Platform**

NEXORA is a role-based Django workspace for managing businesses, branches, inventory, billing, purchasing and operational reporting. It includes a browser interface and a REST API. The project is suitable for a local demonstration and development. Production deployment requires the checks in the operations guide.

## Documentation

| Guide | Contents |
| --- | --- |
| [Project report](docs/project-report.md) | Abstract, objectives, requirements and limitations |
| [Getting started](docs/getting-started.md) | Installation, environment, database and local startup |
| [User guide](docs/user-guide.md) | Roles and step-by-step business workflows |
| [Architecture](docs/architecture.md) | Applications, data relationships and calculations |
| [API reference](docs/api-reference.md) | Authentication, endpoints and request examples |
| [Operations and security](docs/operations.md) | Deployment, workers, backups and security checklist |
| [Free demo deployment](docs/free-deployment.md) | Render and Neon setup, limits and verification |
| [Railway deployment](docs/railway-deployment.md) | Optional usage-based hosting |
| [Testing and troubleshooting](docs/testing.md) | Test commands, verification and common problems |
| [Demo walkthrough](docs/demo.md) | Suggested Arena Fire Tamil demonstration |

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env                     # Windows: copy .env.example .env
```

Edit `.env` with your own settings. For a local SQLite trial, set `DB_ENGINE=sqlite`. For MySQL, configure the database and credentials described in the setup guide.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Register a business as an owner or sign in with an existing account. A developer account is a Django superuser. Start Redis and a Celery worker for background low-stock alerts.

## Main capabilities

- Business registration, branch management and owner, manager and employee roles
- Branch inventory, stock adjustments, barcode/SKU lookup and optional camera scanning
- Employee billing, invoice printing and PDF downloads, discounts, tax and loyalty points
- Suppliers, purchase orders, owner approvals, partial goods receipts and linked expenses
- Smart reorder suggestions, profit estimates, branch comparisons and notifications
- Demand forecasting, Gemini-powered business questions and audit records

## Technology

Python, Django 5.2, Django REST Framework, SimpleJWT, MySQL or local SQLite, Django templates, CSS and JavaScript, Celery/Redis, scikit-learn, Gemini and ReportLab.

## Important boundaries

Supplier records and approvals are internal. NEXORA does not contact suppliers, verify invoices or execute payments. Profit uses current product costs as estimates. Camera scanning depends on browser support and permission. AI and forecast results are advisory. Never commit `.env`, database files or credential files.
