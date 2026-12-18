#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
RAW_METRICS="$REPO_ROOT/evidence/raw-metrics/day1-metrics-raw.txt"
OUTPUT="$REPO_ROOT/evidence/day3-collectors-vs-exposed.md"
DOWNLOADED="$REPO_ROOT/evidence/day3-default-counters-4.10.0.csv"

command -v python3 >/dev/null 2>&1 || {
  printf 'ERROR: python3 is required (standard library only).\n' >&2
  exit 1
}
[[ -f "$RAW_METRICS" ]] || {
  printf 'ERROR: Day 1 raw metrics file is missing: %s\n' "$RAW_METRICS" >&2
  exit 1
}

python3 - "$RAW_METRICS" "$OUTPUT" "$DOWNLOADED" <<'PY'
import csv
import io
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


raw_path, output_name, downloaded_name = map(Path, sys.argv[1:])
api_root = "https://api.github.com/repos/NVIDIA/dcgm-exporter/contents"
tag = "4.10.0"
request_headers = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "gpu-observability-stack-day3-collector-comparison",
}


def get_bytes(url):
    request = urllib.request.Request(url, headers=request_headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def list_files(path="etc"):
    query = urllib.parse.urlencode({"ref": tag})
    url = f"{api_root}/{path}?{query}"
    payload = json.loads(get_bytes(url).decode("utf-8"))
    if not isinstance(payload, list):
        raise RuntimeError(f"GitHub returned an unexpected listing for {path}.")
    names = []
    for item in payload:
        item_path = item.get("path", "")
        if item.get("type") == "file":
            names.append(item_path)
        elif item.get("type") == "dir":
            names.extend(list_files(item_path))
    return names


def parse_collector(contents):
    rows = []
    for row in csv.reader(io.StringIO(contents)):
        if not row or not row[0].strip() or row[0].lstrip().startswith("#"):
            continue
        fields = [column.strip() for column in row]
        if len(fields) < 2:
            continue
        rows.append(
            {
                "field": fields[0],
                "type": fields[1],
                "help": fields[2] if len(fields) > 2 else "",
            }
        )
    return rows


try:
    etc_files = sorted(list_files())
    counters_path = next((name for name in etc_files if name.rsplit("/", 1)[-1] == "default-counters.csv"), None)
    if counters_path is None:
        raise RuntimeError("default-counters.csv was not listed under etc/ at tag 4.10.0.")
    counters_url = f"https://raw.githubusercontent.com/NVIDIA/dcgm-exporter/{tag}/{counters_path}"
    counters_bytes = get_bytes(counters_url)
except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
    print(f"GitHub download failed: {exc}", file=sys.stderr)
    raise SystemExit(1)

counter_text = counters_bytes.decode("utf-8", errors="replace")
configured = parse_collector(counter_text)
raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
exposed = sorted(
    {
        line.split(None, 3)[2]
        for line in raw_text.splitlines()
        if line.startswith("# HELP DCGM_FI_") and len(line.split(None, 3)) >= 3
    }
)

exact_matches = {}
uncertain_matches = {}
unmatched = []
for entry in configured:
    field = entry["field"]
    if entry["type"] == "label":
        continue
    exact = [family for family in exposed if family == field]
    if exact:
        exact_matches[field] = exact
        continue
    prefix_candidates = [
        family
        for family in exposed
        if family.startswith(field) or field.startswith(family)
    ]
    if prefix_candidates:
        uncertain_matches[field] = prefix_candidates
    else:
        unmatched.append(field)

exposed_not_matched = [
    family
    for family in exposed
    if not any(family in exact_matches.get(field, []) for field in exact_matches)
    and not any(family in candidates for candidates in uncertain_matches.values())
]

output_name.parent.mkdir(parents=True, exist_ok=True)
downloaded_name.write_bytes(counters_bytes)
lines = [
    "# Day 3 collector fields vs Day 1 exposed metrics",
    "",
    f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
    f"Source: NVIDIA/dcgm-exporter `etc/` at tag `{tag}` via the GitHub Contents API.",
    f"Default collector saved as `{downloaded_name.relative_to(output_name.parent.parent)}`.",
    "Day 1 metric families come only from `evidence/raw-metrics/day1-metrics-raw.txt`.",
    "",
    "The comparison uses exact names first, then literal prefix relationships. Prefix-only pairs are marked uncertain; no suffix equivalence is inferred.",
    "",
    "## Files listed under `etc/`",
    "",
]
lines.extend(f"- `{name}`" for name in etc_files)
lines.extend(
    [
        "",
        f"## Configured fields and Day 1 families ({len(configured)} active rows)",
        "",
        "| Configured field | Type | Exact Day 1 family |",
        "| --- | --- | --- |",
    ]
)
for entry in configured:
    exact = exact_matches.get(entry["field"], [])
    exact_text = ", ".join(f"`{family}`" for family in exact) if exact else "—"
    label_note = " (label row; attaches a label rather than a family)" if entry["type"] == "label" else ""
    lines.append(f"| `{entry['field']}` | {entry['type']}{label_note} | {exact_text} |")

lines.extend(["", "## Uncertain prefix matches", ""])
if uncertain_matches:
    lines.extend(["| Configured field | Day 1 family candidate(s) |", "| --- | --- |"])
    for field, candidates in uncertain_matches.items():
        lines.append(f"| `{field}` | " + ", ".join(f"`{family}`" for family in candidates) + " |")
else:
    lines.append("None.")

lines.extend(["", "## Configured fields with no prefix match", ""])
if unmatched:
    lines.extend(f"- `{field}`" for field in unmatched)
else:
    lines.append("None.")

lines.extend(["", "## Day 1 families not matched by a configured field", ""])
if exposed_not_matched:
    lines.extend(f"- `{family}`" for family in exposed_not_matched)
else:
    lines.append("None.")
lines.extend(
    [
        "",
        "A configured row without a Day 1 family is not proof that the field is unsupported; the runtime GPU, driver, exporter configuration, and Day 1 capture can differ.",
        "",
        "No GPU UUID labels are included.",
        "",
    ]
)
output_name.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {output_name} and {downloaded_name}.")
PY
