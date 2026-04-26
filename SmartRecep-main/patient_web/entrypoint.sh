#!/bin/sh
set -e
export DJANGO_SETTINGS_MODULE=patient_site.settings

echo "Waiting for Postgres..."
python - << 'PY'
import os, time
import psycopg2
host=os.getenv("DB_HOST","db")
port=int(os.getenv("DB_PORT","5432"))
user=os.getenv("DB_USER","meds")
password=os.getenv("DB_PASSWORD","meds_pass")
name=os.getenv("DB_NAME","medscheduler")

for i in range(60):
    try:
        psycopg2.connect(host=host, port=port, user=user, password=password, dbname=name).close()
        print("Postgres is ready.")
        break
    except Exception as e:
        print(f"DB not ready yet ({i}/60):", e)
        time.sleep(2)
else:
    raise SystemExit("DB not ready after waiting 120s.")
PY

echo "Running migrations..."
python manage.py migrate

echo "Starting dev server..."
exec python manage.py runserver 0.0.0.0:8000
