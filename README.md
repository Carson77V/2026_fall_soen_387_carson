# Golf Schedule Management System (GSMS)

A Flask implementation of the supplied OpenAPI 3.1 contract. It includes SQLite persistence, SQLAlchemy, Alembic migrations, JWT authorization, bcrypt password hashing, Docker Compose, Mailjet email delivery through a transactional outbox, a plain HTML/CSS/JavaScript interface, and Flask-Limiter.

## Run with Docker
1. Create a `.env` file following this format: 
SECRET_KEY=d9jvm30sjc1zp04rhq28fpls8dnt94mv
JWT_SECRET_KEY=1ld9pv3z9srh03fy7siq2jmvb05jzafo
DATABASE_URL=sqlite:////app/instance/gsms.db
MAILJET_API_KEY=
MAILJET_SECRET_KEY=
MAILJET_SENDER_EMAIL=no-reply@example.com
MAILJET_SENDER_NAME=G1 Golf
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=ChangeMe123!
Mailjet values may remain empty while testing; email jobs will remain visible as failed/retryable outbox records.
2. Run `docker compose up --build`.
3. Open `http://localhost:5000` or `http://localhost:5001 for the web UI or `http://localhost:5000/docs` for Swagger UI.

The named Docker volume preserves `instance/gsms.db` between container restarts. The seed command creates seven days of half-hour tee times and one admin using `ADMIN_EMAIL` and `ADMIN_PASSWORD`.

## Local development
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
flask --app run.py db upgrade
flask --app run.py seed
flask --app run.py run --debug
```
Run the email worker separately with `python worker.py`.

## Important implementation choices
- `POST /reservations` requires `Idempotency-Key`. Reusing the same key and body returns the stored response; using it with a different body returns 409.
- Reservation create/update executes `BEGIN IMMEDIATE` before checking capacity. SQLite therefore serializes competing writers so two requests cannot both consume the same remaining places.
- Golfers only read, update, and delete their own reservations. Admin JWTs can manage all reservations and create tee times.
- Reservation and outbox rows are committed in the same database transaction. Mailjet is therefore outside the booking request's critical path.
- Gunicorn uses one process because SQLite coordinates concurrent threads safely here and the app is intentionally small. 

## Useful API flow
1. `POST /auth/register`
2. `POST /auth/login`, then copy the token.
3. `GET /tee-times?date=YYYY-MM-DD`
4. `POST /reservations` with `Authorization: Bearer <token>` and a unique `Idempotency-Key`.

## Tests
Run `pytest` after installing `pytest` if desired.


## Concurrency demonstration against Docker

The integration demo at `tests/concurrency_demo.py` sends eight booking requests at once to one newly created tee time. Each request asks for all four places. A correct run returns one `201` booking and seven `409` capacity conflicts, for a total of four accepted players. The script exits unsuccessfully if the slot is oversold or the expected capacity was not accepted. It creates a temporary golfer and a new tee time, so it does not alter existing reservations.

Start the Docker Compose app with `docker compose up --build`. Then, from the project directory on the host, install the demo dependencies and run the script (the host port in `docker-compose.yml` is 5001):

```bash
python3 -m pip install -r requirements-test.txt
python3 tests/concurrency_demo.py --base-url http://localhost:5001
```

If the seeded admin credentials differ from the defaults, pass them explicitly or set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in the shell running the script:

```bash
python3 tests/concurrency_demo.py \
  --base-url http://localhost:5001 \
  --admin-email admin@example.com \
  --admin-password 'your-admin-password'
```

The demo targets the deployed HTTP API from outside Docker. The demo uses `requests`, included through `requirements-test.txt`; installing this file also installs application requirements for the host Python environment. The app itself does not need to be rebuilt just to run the demo.
