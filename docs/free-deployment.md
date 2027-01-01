# Free NEXORA demo deployment

This setup uses a Render Free web service and a Neon Free PostgreSQL database. It is intended for demos and testing. Render spins down after 15 minutes of inactivity and can take about a minute to wake. Free services have usage limits and no production uptime guarantee. Neon Free currently includes 1 GB storage, 100 CU-hours and 5 GB transfer per project per month. Exceeding limits can suspend service or writes. Check the provider dashboards for current limits.

## Setup

1. Create a [Neon](https://neon.com/) Free project. Choose a nearby region and copy its PostgreSQL connection string with `sslmode=require`. Keep it private.
2. Put the project in a private Git repository. Do not commit `.env`, database files, credential files, or keys. Review the repository before connecting it to a host.
3. Sign in to [Render](https://render.com/), connect the repository, and create a Blueprint from `render.yaml`. Select the Free plan. Enter the Neon connection string as `DATABASE_URL` when prompted. The Blueprint generates `DJANGO_SECRET_KEY` and enables HTTPS and inline notifications.
4. Apply the Blueprint. The service builds static assets and runs migrations on startup. Open the HTTPS URL shown by Render and register a new business owner. Check login, branch assignment, billing, invoice printing and inventory changes.
5. For sample records, run `python manage.py seed_nexora_demo` against the demo database from a trusted local environment with its `DATABASE_URL` configured. The command creates accounts with unusable passwords. Register your own owner account for interactive testing. Never point sample commands at a real business database.

The app defaults to MySQL locally. A `DATABASE_URL` overrides local database settings. The Render build excludes the MySQL driver and installs PostgreSQL dependencies. The free setup runs low-stock notification tasks inline with `NEXORA_INLINE_TASKS=True`. A dedicated Redis/Celery worker is needed for the normal asynchronous setup. The forecasting endpoint loads its ML libraries only when used.

## Security and limits

Do not upload existing customer data, passwords, or local databases to a demo. The deployment starts with an empty database. Store secrets only in environment settings. Do not enable debug mode publicly. Gemini requires a separately configured API key and may incur provider charges, so it is left disabled. Review provider usage and avoid upgrading if the budget is zero. For real business use, arrange reliable backups, monitoring and a production hosting plan.

Official references: [Render free limits](https://render.com/docs/free), [Render Django deployment](https://render.com/docs/deploy-django), [Neon plans](https://neon.com/docs/introduction/plans).
