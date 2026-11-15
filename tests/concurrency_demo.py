"""Demonstrate that simultaneous bookings cannot oversell a tee time.

Run against an already-running service, for example:
    python tests/concurrency_demo.py --base-url http://localhost:5001

The script creates a temporary golfer account and tee time through the API,
then releases a burst of four-player booking requests at the same time. It
expects exactly one booking to fit in the tee time's four-player capacity.
"""

import argparse
import concurrent.futures
import json
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone

import requests

REQUEST_COUNT = 8
PLAYERS_PER_REQUEST = 4


def register_and_login(session, base_url):
    """Create a unique test golfer and return its bearer token."""
    unique_id = uuid.uuid4().hex
    account = {
        "name": "Concurrency Demo",
        "email": f"concurrency-{unique_id}@example.test",
        "password": f"Test-{unique_id}-Password",
    }
    response = session.post(f"{base_url}/auth/register", json=account, timeout=15)
    response.raise_for_status()

    response = session.post(
        f"{base_url}/auth/login",
        json={"email": account["email"], "password": account["password"]},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()["token"]


def login_as_admin(session, base_url, email, password):
    """Log in with the seeded administrator account."""
    response = session.post(
        f"{base_url}/auth/login",
        json={"email": email, "password": password},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()["token"]


def create_tee_time(session, base_url, token):
    """Create an isolated future tee time using the admin API."""
    tee_time = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    response = session.post(
        f"{base_url}/admin/tee-times",
        headers={"Authorization": f"Bearer {token}"},
        json={"dateTime": tee_time.isoformat()},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()["id"]


def send_booking(base_url, token, tee_time_id, start_gate):
    """Wait for the shared start signal, then try to book full capacity."""
    start_gate.wait(timeout=20)
    response = requests.post(
        f"{base_url}/reservations",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
        },
        json={"teeTimeId": tee_time_id, "players": PLAYERS_PER_REQUEST},
        timeout=45,
    )
    try:
        body = response.json()
    except ValueError:
        body = {"message": response.text[:300]}
    return response.status_code, body


def main():
    """Run the contention demo and fail if results are inconsistent."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://localhost:5001",
        help="Base URL of the deployed service (default: %(default)s)",
    )
    parser.add_argument(
        "--admin-email",
        default=os.getenv("ADMIN_EMAIL", "admin@example.com"),
        help="Seeded admin email (default: ADMIN_EMAIL or admin@example.com)",
    )
    parser.add_argument(
        "--admin-password",
        default=os.getenv("ADMIN_PASSWORD", "ChangeMe123!"),
        help="Seeded admin password (default: ADMIN_PASSWORD or ChangeMe123!)",
    )
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    with requests.Session() as session:
        golfer_token = register_and_login(session, base_url)
        admin_token = login_as_admin(
            session, base_url, args.admin_email, args.admin_password
        )
        tee_time_id = create_tee_time(session, base_url, admin_token)

    print(f"Created tee time {tee_time_id} with capacity {PLAYERS_PER_REQUEST}.")
    print(
        f"Launching {REQUEST_COUNT} simultaneous bookings "
        f"of {PLAYERS_PER_REQUEST} players..."
    )

    start_gate = threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=REQUEST_COUNT) as executor:
        futures = [
            executor.submit(send_booking, base_url, golfer_token, tee_time_id, start_gate)
            for _ in range(REQUEST_COUNT)
        ]
        start_gate.set()
        results = [future.result() for future in futures]

    accepted_players = sum(
        body.get("players", 0) for status, body in results if status == 201
    )
    accepted_count = sum(status == 201 for status, _ in results)
    print("Response counts:")
    for status in sorted({status for status, _ in results}):
        print(f"  HTTP {status}: {sum(code == status for code, _ in results)}")
    print(f"Accepted reservations: {accepted_count}")
    print(f"Total accepted players: {accepted_players}/{PLAYERS_PER_REQUEST}")

    for status, body in results:
        if status not in (201, 409):
            print(f"Unexpected HTTP {status}: {json.dumps(body)}")
            raise SystemExit(1)

    if accepted_players > PLAYERS_PER_REQUEST:
        raise SystemExit("FAIL: the tee time was oversold.")
    if accepted_players != PLAYERS_PER_REQUEST:
        raise SystemExit(
            "FAIL: expected the available capacity to be filled exactly once; "
            f"observed {accepted_players} accepted players."
        )

    print("PASS: simultaneous requests did not oversell the tee time.")


if __name__ == "__main__":
    main()
