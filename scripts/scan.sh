#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

SCAN_DIR="$REPO_ROOT/scans"
TRIVY_IMAGE="docker.io/aquasec/trivy:0.69.3"
TRIVY_TIMEOUT="${TRIVY_TIMEOUT:-20m}"
SERVICES=(dcgm-exporter prometheus grafana)
IMAGE_REFS=()

mkdir -p "$SCAN_DIR"
for service in "${SERVICES[@]}"; do
  image_ref="$(grep -A 10 "^  ${service}:" compose.yaml | sed -n 's/^[[:space:]]*image:[[:space:]]*//p' | head -n 1)"
  if [[ ! "$image_ref" =~ @sha256:[a-f0-9]{64}$ ]]; then
    echo "Could not read a tag@digest image reference for $service from compose.yaml." >&2
    exit 1
  fi
  IMAGE_REFS+=("$image_ref")
done

tmpdir="$(mktemp -d "$SCAN_DIR/.trivy-scan.XXXXXX")"
trap 'rm -rf "$tmpdir"' EXIT
mkdir -p "$tmpdir/cache"

# Task 1 uses Trivy 0.69.3. The registry tag's availability is [verify].
version_output="$(podman run --rm "$TRIVY_IMAGE" version)"
trivy_version="$(printf '%s\n' "$version_output" | awk -F': ' '/^Version:/ {print $2; exit}')"
if [[ "$trivy_version" != "0.69.3" && "$trivy_version" != "v0.69.3" ]]; then
  echo "Expected Trivy 0.69.3, but the container reported '${trivy_version:-unknown}'." >&2
  exit 1
fi

for index in "${!SERVICES[@]}"; do
  service="${SERVICES[$index]}"
  image_ref="${IMAGE_REFS[$index]}"
  if ! podman image exists "$image_ref"; then
    echo "Pinned image is not present locally: $image_ref" >&2
    echo "Pull it from compose.yaml before running this script." >&2
    exit 1
  fi

  image_bytes="$(podman image inspect --format '{{.Size}}' "$image_ref")"
  if [[ ! "$image_bytes" =~ ^[0-9]+$ ]]; then
    echo "Could not determine stored size for $image_ref." >&2
    exit 1
  fi
  available_kib="$(df -Pk "$SCAN_DIR" | awk 'NR == 2 {print $4}')"
  required_bytes=$((image_bytes + image_bytes / 4 + 536870912))
  available_bytes=$((available_kib * 1024))
  if (( available_bytes < required_bytes )); then
    echo "Insufficient free space to save $service: need about $((required_bytes / 1048576)) MiB, have $((available_bytes / 1048576)) MiB." >&2
    exit 1
  fi

  archive="$tmpdir/$service.tar"
  echo "Saving $service image to a temporary archive..."
  podman save --output "$archive" "$image_ref"
  echo "Scanning $service with Trivy $trivy_version..."
  podman run --rm \
    --volume "$tmpdir:/work:Z" \
    "$TRIVY_IMAGE" image \
    --input "/work/$service.tar" \
    --cache-dir /work/cache \
    --scanners vuln \
    --severity HIGH,CRITICAL \
    --timeout "$TRIVY_TIMEOUT" \
    --exit-code 0 \
    --format json \
    --output "/work/$service-trivy.json"
  rm -f "$archive"
done

for service in "${SERVICES[@]}"; do
  mv "$tmpdir/$service-trivy.json" "$SCAN_DIR/$service-trivy.json"
done
version_output="$(podman run --rm --volume "$tmpdir:/work:Z" "$TRIVY_IMAGE" version)"
printf '%s\n' "$version_output" > "$tmpdir/trivy-version.txt"
trivy_version="$(printf '%s\n' "$version_output" | awk -F': ' '/^Version:/ {print $2; exit}')"
db_version="$(printf '%s\n' "$version_output" | awk '/Vulnerability DB:/ {in_db=1; next} in_db && /Version:/ {sub(/^.*Version:[[:space:]]*/, ""); print; exit}')"
db_version="${db_version:-not reported by Trivy}"

python3 - "$SCAN_DIR" "$trivy_version" "$db_version" "${SERVICES[@]}" "${IMAGE_REFS[@]}" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

scan_dir = Path(sys.argv[1])
trivy_version, db_version = sys.argv[2:4]
services = sys.argv[4:7]
image_refs = sys.argv[7:10]
if len(services) != 3 or len(image_refs) != 3:
    raise SystemExit("Expected three pinned image scan reports.")

counts = []
for service, image_ref in zip(services, image_refs):
    report_path = scan_dir / f"{service}-trivy.json"
    with report_path.open(encoding="utf-8") as handle:
        report = json.load(handle)
    findings = [
        vulnerability
        for result in report.get("Results", []) or []
        for vulnerability in (result.get("Vulnerabilities") or [])
    ]
    counts.append(
        (
            service,
            image_ref,
            sum(item.get("Severity") == "HIGH" for item in findings),
            sum(item.get("Severity") == "CRITICAL" for item in findings),
        )
    )

scan_date = datetime.now(timezone.utc).date().isoformat()
lines = [
    "# Trivy scan summary",
    "",
    f"- Scan date (UTC): {scan_date}",
    f"- Trivy version: {trivy_version}",
    f"- Vulnerability database version: {db_version}",
    "- Scope: vulnerability scanner, HIGH and CRITICAL severities.",
    "",
    "| Image | Pinned reference | HIGH | CRITICAL |",
    "| --- | --- | ---: | ---: |",
]
lines.extend(f"| {name} | `{image}` | {high} | {critical} |" for name, image, high, critical in counts)
lines.extend(("", "Counts are derived from the JSON reports in this directory."))
(scan_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

echo "Scan JSON and SUMMARY.md were written under scans/. Create scans/TRIAGE.md after reviewing the JSON findings."
