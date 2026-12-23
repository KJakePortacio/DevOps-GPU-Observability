#!/usr/bin/env python3
"""Append Prometheus alert samples and detected resolutions without UUIDs."""

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALERTS_URL = "http://127.0.0.1:9090/api/v1/alerts"
POLL_SECONDS = 5
UUID_PATTERN = re.compile(r"GPU-[A-Fa-f0-9-]{8,}")


def positive_int(value):
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def fetch_alerts():
    request = urllib.request.Request(ALERTS_URL, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"Prometheus alerts request failed: {exc}") from exc
    if payload.get("status") != "success":
        message = payload.get("error") or payload.get("errorType") or "unknown Prometheus error"
        raise RuntimeError(f"Prometheus alerts request failed: {message}")
    alerts = payload.get("data", {}).get("alerts", [])
    if not isinstance(alerts, list):
        raise RuntimeError("Prometheus returned an invalid alerts list.")
    return alerts


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def csv_row(alert, timestamp):
    labels = alert.get("labels", {})
    gpu = labels.get("gpu", "") if isinstance(labels, dict) else ""
    if UUID_PATTERN.search(str(gpu)):
        gpu = "[redacted]"
    return {
        "timestamp_utc": timestamp,
        "alertname": labels.get("alertname", "") if isinstance(labels, dict) else "",
        "state": alert.get("state", ""),
        "activeAt": alert.get("activeAt", ""),
        "gpu": gpu,
    }


def alert_key(alert_row, alert):
    labels = alert.get("labels", {})
    if not isinstance(labels, dict):
        labels = {}
    return (
        alert_row["alertname"],
        alert_row["gpu"],
        str(labels.get("job", "")),
        str(labels.get("instance", "")),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", required=True, type=positive_int, help="watch time in seconds")
    parser.add_argument("--label", required=True, help="safe filename label: letters, digits, _ or -")
    parser.add_argument(
        "--output",
        type=Path,
        help="optional CSV path relative to the repository root (default: evidence/day5-alerts-<label>.csv)",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.label):
        parser.error("--label must start with a letter or digit and contain only letters, digits, _ or -")

    if args.output is None:
        output_path = ROOT / "evidence" / f"day5-alerts-{args.label}.csv"
    else:
        output_path = (ROOT / args.output).resolve()
        if ROOT != output_path and ROOT not in output_path.parents:
            parser.error("--output must stay inside the repository")
        if output_path.suffix.lower() != ".csv":
            parser.error("--output must end in .csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not output_path.exists() or output_path.stat().st_size == 0
    deadline = time.monotonic() + args.duration

    with output_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=("timestamp_utc", "alertname", "state", "activeAt", "gpu"),
        )
        if needs_header:
            writer.writeheader()
            handle.flush()
        previous_alerts = {}
        while True:
            alerts = fetch_alerts()
            timestamp = utc_timestamp()
            current_alerts = {}
            for alert in alerts:
                if isinstance(alert, dict):
                    row = csv_row(alert, timestamp)
                    key = alert_key(row, alert)
                    writer.writerow(row)
                    current_alerts[key] = row
            for key, previous_row in previous_alerts.items():
                if key not in current_alerts:
                    writer.writerow({**previous_row, "timestamp_utc": timestamp, "state": "inactive"})
            handle.flush()
            previous_alerts = current_alerts
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(POLL_SECONDS, remaining))

    print(f"Wrote alert samples to {output_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
