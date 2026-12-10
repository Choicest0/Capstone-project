import json
import os
import time
import requests
from mock_api import MockTicketAPI


def fetch_all(api, per_page=50, sleep=time.sleep):
    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": f"Bearer {token}"}

    page = 1
    rows = []
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0,
    }

    while True:
        attempts = 0
        while True:
            try:
                resp = api.get(page=page, per_page=per_page, headers=headers)
                stats["api_calls"] += 1
            except requests.exceptions.Timeout:
                attempts += 1
                stats["timeouts"] += 1
                if attempts >= 5:
                    raise
                wait = 2 ** (attempts - 1)
                sleep(wait)
                stats["simulated_wait_seconds"] += wait
                continue

            if resp.status_code in (400, 401):
                raise RuntimeError(f"HTTP {resp.status_code}")

            if resp.status_code == 429:
                attempts += 1
                stats["rate_limited_429"] += 1
                if attempts >= 5:
                    raise RuntimeError("Max retries exceeded on 429")
                    retry_after = resp.headers.get("Retry-After")
                    wait = int(retry_after) if retry_after is not None else 2 ** (attempts - 1)
                    sleep(wait)
                    stats["simulated_wait_seconds"] += wait
                    continue

            if resp.status_code == 200:
                data = resp.json()
                if not data:
                done = True
                break
                    
                stats["pages_with_data"] += 1
                rows.extend(data)
                page += 1
                break

    seen = set()
unique_rows = []
for r in rows:
    tid = r["ticket_id"]
    if tid not in seen:
        seen.add(tid)
        unique_rows.append(r)

stats["raw_rows_fetched"] = len(rows)
    stats["unique_tickets"] = len(unique_rows)
    stats["duplicates_removed"] = len(rows) - len(unique_rows)
    return unique_rows, stats


if __name__ == "__main__":
    rows, stats = fetch_all(MockTicketAPI(), per_page=50, sleep=lambda s: None)

    unauth_resp = MockTicketAPI().get(page=1, per_page=50)
    stats["auth_failure_status"] = unauth_resp.status_code
    stats["auth_failure_retried"] = False

    os.makedirs("outputs", exist_ok=True)
    with open("outputs/ingest_report.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)



