# Testing and troubleshooting

## Automated checks

Run in an activated environment from the repository root. SQLite is useful for an isolated test run.

```bash
DB_ENGINE=sqlite python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

On PowerShell set `$env:DB_ENGINE='sqlite'` before the test command and remove it afterward with `Remove-Item Env:DB_ENGINE`. Tests create a separate test database. Run the suite against a staging MySQL database as well when verifying row locking and database-specific behavior.

The suite covers registration, role access, branch assignments, billing, stock, receipt expenses, approvals, report scoping, notification ownership, invoice PDF access and barcode/reorder workflows.

Run focused tests when investigating a module

```bash
DB_ENGINE=sqlite python manage.py test config.test_role_workflows
DB_ENGINE=sqlite python manage.py test apps.procurement.test_receipt_workflow
DB_ENGINE=sqlite python manage.py test config.test_insights config.test_stock_tools
```

## Manual acceptance checks

- Register a new business and sign in as its owner. Create a branch, assign a manager and create an employee.
- Sign in as the employee. Create a bill, check stock reduction and download the PDF. Attempt an excessive quantity and confirm no sale is recorded.
- Submit a purchase as the manager. Review it as the owner. Receive a partial delivery, check stock and the linked expense, then receive the remainder.
- Check that a different business cannot see the order, invoice, report or notification. Verify an employee cannot approve purchases.
- Review reorder suggestions before and after an open order. Scan a known SKU and barcode using the keyboard, then test camera support on a compatible device.
- Compare profit and branch reports for a known date range. Check the audit log and notification read state.
- Test the forecast with enough history and the assistant with a configured Gemini key. Verify the UI explains missing prerequisites.

## Common problems

| Symptom | Check |
| --- | --- |
| Database connection fails | Verify MySQL is running, credentials and host/port match `.env`, and the user has access to the database. |
| Missing table or column | Run `python manage.py showmigrations` and apply migrations to the intended database. |
| CSS or JavaScript looks old | Hard-refresh the browser and confirm static assets are served from the current release. |
| A page returns 403 | Check the signed-in role, active membership and branch assignment. |
| Billing reports insufficient stock | Check the employee's branch stock and reduce quantity or receive replenishment. |
| No reorder suggestions | Review reorder thresholds, recent sales and pending or ordered quantities. |
| No camera option works | Use a secure context and a browser supporting `BarcodeDetector`, grant camera access, or use a USB scanner/manual code. |
| Low-stock alerts do not arrive | Check Redis, Celery worker logs, recipient assignments and whether stock crossed the threshold. |
| Forecast unavailable | The selected product needs at least 45 days in the historical window. |
| AI service unavailable | Check `GEMINI_API_KEY`, model availability, network access and service limits. |
| PDF generation fails | Install `requirements.txt` and ensure the bundled `apps/sales/pdf_fonts/` files are present. |

Never paste credentials, tokens or private customer data into issue reports. Capture the route, role, time and a redacted error message instead.
