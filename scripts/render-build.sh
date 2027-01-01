#!/usr/bin/env bash
set -euo pipefail

# MySQL is the local default. Render uses Neon PostgreSQL instead.
grep -v '^mysqlclient==' requirements.txt > /tmp/nexora-render-requirements.txt
python -m pip install -r /tmp/nexora-render-requirements.txt -r requirements-render.txt
python manage.py collectstatic --noinput
