#!/usr/bin/env python3
"""Summarize Day 3 phase metrics from the local Prometheus API."""

import argparse
import csv
import json
import math
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PHASES_CSV = ROOT / "evidence" / "day3-phases.csv"
ENVIRONMENT_FILE = ROOT / "evidence" / "day3-environment.txt"
SUMMARY_MD = ROOT / "evidence" / "day3-phase-summary.md"
SUMMARY_JSON = ROOT / "evidence" / "day3-phase-summary.json"
PROMETHEUS_URL = "http://127.0.0.1:9090/api/v1/query"
SETTLING_SECONDS = 15
MIB = 1024 * 1024

METRICS = [
    {
        "key": "gpu_util_ratio",
        "family": "DCGM_FI_DEV_GPU_UTIL_RATIO",
        "label": "GPU utilization",
        "unit": "ratio (0–1)",
        "scale": 1.0,
        "digits": 4,
    },
    {
        "key": "fb_used_mib",
        "family": "DCGM_FI_DEV_FB_USED_BYTES",
        "label": "Framebuffer used",
        "unit": "MiB",
        "scale": 1.0 / MIB,
        "digits": 1,
    },
    {
        "key": "board_power_watts",
        "family": "DCGM_FI_DEV_BOARD_POWER_WATTS",
        "label": "Board power",
        "unit": "W",
        "scale": 1.0,
        "digits": 2,
    },
    {
        "key": "gpu_temp_celsius",
        "family": "DCGM_FI_DEV_GPU_TEMP_CELSIUS",
        "label": "GPU temperature",
        "unit": "°C",
        "scale": 1.0,
        "digits": 1,
    },
    {
        "key": "sm_clock_mhz",
        "family": "DCGM_FI_DEV_SM_CLOCK_HERTZ",
        "label": "SM clock",
        "unit": "MHz",
        "scale": 1.0 / 1_000_000,
        "digits": 0,
    },
    {
        "key": "memory_clock_mhz",
        "family": "DCGM_FI_DEV_MEMORY_CLOCK_HERTZ",
        "label": "Memory clock",
        "unit": "MHz",
        "scale": 1.0 / 1_000_000,
        "digits": 0,
    },
    {
        "key": "memory_util_ratio",
        "family": "DCGM_FI_DEV_MEMORY_UTIL_RATIO",
        "label": "Memory utilization",
        "unit": "ratio (0–1)",
        "scale": 1.0,
        "digits": 4,
    },
]


def redact(text):
    return re.sub(r"GPU-[A-Za-z0-9-]+", "GPU-REDACTED", str(text))


def load_phases(path):
    phases = []
    if not path.is_file():
        return phases
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        expected = {"phase", "start_epoch", "end_epoch", "description"}
        if not reader.fieldnames or not expected.issubset(reader.fieldnames):
            raise ValueError(f"{path} must have columns: phase,start_epoch,end_epoch,description")
        for row_number, row in enumerate(reader, start=2):
            try:
                start = int(row["start_epoch"])
                end = int(row["end_epoch"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid phase timestamps on CSV row {row_number}.") from exc
            if end <= start:
                raise ValueError(f"Phase CSV row {row_number} ends before it starts.")
            phases.append(
                {
                    "phase": redact(row["phase"] or ""),
                    "start_epoch": start,
                    "end_epoch": end,
                    "description": redact(row["description"] or ""),
                }
            )
    return phases


def query_prometheus(expression, evaluation_epoch):
    query_url = PROMETHEUS_URL + "?" + urllib.parse.urlencode(
        {"query": expression, "time": str(evaluation_epoch)}
    )
    request = urllib.request.Request(query_url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(redact(f"Prometheus request failed: {exc}")) from exc
    if payload.get("status") != "success":
        message = payload.get("error") or payload.get("errorType") or "unknown Prometheus error"
        raise RuntimeError(redact(f"Prometheus query failed: {message}"))
    data = payload.get("data", {})
    if data.get("resultType") != "vector":
        raise RuntimeError("Prometheus returned a non-vector result.")
    values = []
    for sample in data.get("result", []):
        pair = sample.get("value")
        if not isinstance(pair, list) or len(pair) < 2:
            continue
        try:
            value = float(pair[1])
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            values.append(value)
    return values


def scalar_query(expression, epoch):
    values = query_prometheus(expression, epoch)
    return values[0] if values else None


def phase_metrics(phase, errors):
    usable_start = phase["start_epoch"] + SETTLING_SECONDS
    window_seconds = phase["end_epoch"] - usable_start
    result = {
        "phase": phase["phase"],
        "description": phase["description"],
        "start_epoch": phase["start_epoch"],
        "end_epoch": phase["end_epoch"],
        "window_start_epoch": usable_start,
        "window_seconds": max(0, window_seconds),
        "sample_count": None,
        "metrics": {},
    }

    if window_seconds <= 0:
        errors.append(
            f"Phase {phase['phase']} has no analysis window after skipping {SETTLING_SECONDS}s."
        )
        for metric in METRICS:
            result["metrics"][metric["key"]] = {"average": None, "maximum": None}
        result["metrics"]["energy_derived_watts"] = {"average": None, "maximum": None}
        return result

    duration = f"{window_seconds}s"
    for metric in METRICS:
        family = metric["family"]
        try:
            average_values = query_prometheus(
                f"avg(avg_over_time({family}[{duration}]))", phase["end_epoch"]
            )
            maximum_values = query_prometheus(
                f"max(max_over_time({family}[{duration}]))", phase["end_epoch"]
            )
            average = average_values[0] * metric["scale"] if average_values else None
            maximum = maximum_values[0] * metric["scale"] if maximum_values else None
        except RuntimeError as exc:
            errors.append(f"Phase {phase['phase']} {family}: {redact(exc)}")
            average = maximum = None
        result["metrics"][metric["key"]] = {"average": average, "maximum": maximum}

    energy_metric = "DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL"
    try:
        energy_values = query_prometheus(
            f"sum(increase({energy_metric}[{duration}])) / {window_seconds}",
            phase["end_epoch"],
        )
        energy_watts = energy_values[0] if energy_values else None
    except RuntimeError as exc:
        errors.append(f"Phase {phase['phase']} {energy_metric}: {redact(exc)}")
        energy_watts = None
    result["metrics"]["energy_derived_watts"] = {
        "average": energy_watts,
        "maximum": None,
    }

    try:
        counts = query_prometheus(
            f"max(count_over_time(DCGM_FI_DEV_GPU_UTIL_RATIO[{duration}]))",
            phase["end_epoch"],
        )
        result["sample_count"] = int(counts[0]) if counts else None
    except RuntimeError as exc:
        errors.append(f"Phase {phase['phase']} sample count: {redact(exc)}")
    return result


def read_intervals():
    prom_interval = "TBD (measured)"
    prom_file = ROOT / "prometheus" / "prometheus.yml"
    if prom_file.is_file():
        match = re.search(r"^\s*scrape_interval:\s*([^\s#]+)", prom_file.read_text(), re.MULTILINE)
        if match:
            prom_interval = match.group(1)

    exporter_intervals = []
    if ENVIRONMENT_FILE.is_file():
        text = ENVIRONMENT_FILE.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if line.startswith("Exporter collect-interval environment:"):
                exporter_intervals.append(line.split(":", 1)[1].strip())
    exporter_interval = exporter_intervals[-1] if exporter_intervals else "TBD (measured)"
    return prom_interval, exporter_interval


def display(value, digits):
    if value is None:
        return "no data"
    return f"{value:.{digits}f}"


def render_markdown(phases, errors, prom_interval, exporter_interval):
    lines = [
        "# Day 3 GPU workload phase summary",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        f"Prometheus scrape interval: `{prom_interval}`. Exporter collect interval recorded for the latest run: `{redact(exporter_interval)}`.",
        f"The first {SETTLING_SECONDS} seconds of each phase are excluded. Sample count is the number of Prometheus GPU utilization samples in the remaining window (maximum across returned GPU series).",
        "",
        "Values are average / maximum over each phase window. Energy-derived watts is one window-average value: `increase(DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL) / window_seconds`.",
        "",
    ]
    phase_headers = [f"{p['phase']}: {p['description']}" for p in phases]
    if phases:
        lines.append("| Metric | Unit | " + " | ".join(phase_headers) + " |")
        lines.append("| --- | --- | " + " | ".join("---" for _ in phases) + " |")
        for metric in METRICS:
            cells = []
            for phase in phases:
                values = phase["metrics"].get(metric["key"], {})
                cells.append(
                    f"{display(values.get('average'), metric['digits'])} / "
                    f"{display(values.get('maximum'), metric['digits'])}"
                )
            lines.append(f"| {metric['label']} | {metric['unit']} | " + " | ".join(cells) + " |")
        energy_cells = [
            display(p["metrics"].get("energy_derived_watts", {}).get("average"), 2)
            for p in phases
        ]
        lines.append("| Energy-derived average power | W | " + " | ".join(energy_cells) + " |")
        lines.append(
            "| Sample count | samples | "
            + " | ".join("TBD (measured)" if p["sample_count"] is None else str(p["sample_count"]) for p in phases)
            + " |"
        )
    else:
        lines.extend(
            [
                "| Metric | Unit | Result |",
                "| --- | --- | --- |",
                "| GPU utilization | ratio (0–1) | TBD (measured) |",
                "| Framebuffer used | MiB | TBD (measured) |",
                "| Board power | W | TBD (measured) |",
                "| Energy-derived average power | W | TBD (measured) |",
                "| GPU temperature | °C | TBD (measured) |",
                "| SM clock | MHz | TBD (measured) |",
                "| Memory clock | MHz | TBD (measured) |",
                "| Memory utilization | ratio (0–1) | TBD (measured) |",
                "| Sample count | samples | TBD (measured) |",
                "",
                "No phase records are available yet. Run `workload/run-phases.sh` on the GPU host, then run `python3 workload/analyze.py`.",
            ]
        )

    lines.extend(["", "## Phase windows", ""])
    if phases:
        lines.extend(
            [
                "| Phase | Description | Start epoch | End epoch | Analysis window | Samples |",
                "| --- | --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for phase in phases:
            samples = "TBD (measured)" if phase["sample_count"] is None else str(phase["sample_count"])
            lines.append(
                f"| {phase['phase']} | {phase['description']} | {phase['start_epoch']} | "
                f"{phase['end_epoch']} | {phase['window_seconds']} s | {samples} |"
            )
    else:
        lines.append("Phase timestamps: TBD (measured); see `evidence/day3-phases.csv` after the host run.")

    if errors:
        lines.extend(["", "## Data gaps and query errors", ""])
        lines.extend(f"- {redact(error)}" for error in errors)
    lines.extend(
        [
            "",
            "No GPU UUID labels are included in this report.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phases", type=Path, default=PHASES_CSV, help="phase CSV path")
    parser.add_argument("--markdown", type=Path, default=SUMMARY_MD, help="summary Markdown output")
    parser.add_argument("--json", type=Path, default=SUMMARY_JSON, help="summary JSON output")
    args = parser.parse_args()

    try:
        phases = load_phases(args.phases)
    except (OSError, ValueError) as exc:
        print(f"Could not read phase CSV: {redact(exc)}", file=sys.stderr)
        return 2

    if not args.phases.is_file():
        print(
            f"No phase CSV found at {args.phases}; writing a TBD (measured) summary. "
            "Run workload/run-phases.sh on the GPU host first.",
            file=sys.stderr,
        )

    errors = []
    summarized = [phase_metrics(phase, errors) for phase in phases]
    prom_interval, exporter_interval = read_intervals()
    markdown = render_markdown(summarized, errors, prom_interval, exporter_interval)
    document = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "settling_seconds": SETTLING_SECONDS,
        "prometheus_scrape_interval": prom_interval,
        "exporter_collect_interval": redact(exporter_interval),
        "sample_count_metric": "DCGM_FI_DEV_GPU_UTIL_RATIO",
        "phases": summarized,
        "query_errors": [redact(error) for error in errors],
        "uuid_labels_included": False,
    }
    try:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(markdown, encoding="utf-8")
        args.json.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"Could not write summary files: {redact(exc)}", file=sys.stderr)
        return 2

    for error in errors:
        print(f"WARNING: {redact(error)}", file=sys.stderr)
    print(f"Wrote {args.markdown} and {args.json}.")
    if errors:
        print("Some values are no data because queries failed or returned empty results.", file=sys.stderr)
    elif phases:
        print("Summary queries completed; empty metric results are labeled no data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
