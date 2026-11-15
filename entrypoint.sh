#!/bin/sh
# Prepare the persistent database, apply migrations, and start the web server.
set -e

mkdir -p /app/instance
flask --app run.py db upgrade
flask --app run.py seed
exec gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 8 "run:app"
