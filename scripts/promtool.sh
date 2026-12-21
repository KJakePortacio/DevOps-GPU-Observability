#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

# Run this on the GPU host, where Podman is available.
PROMETHEUS_IMAGE="$(grep -A 8 '^  prometheus:' compose.yaml | sed -n 's/^[[:space:]]*image:[[:space:]]*//p' | head -n 1)"
if [[ ! "$PROMETHEUS_IMAGE" =~ @sha256:[a-f0-9]{64}$ ]]; then
  echo "Could not read a tag@digest Prometheus image from compose.yaml." >&2
  exit 1
fi

run_promtool() {
  podman run --rm --network none \
    --volume "$REPO_ROOT/prometheus:/cfg:ro,Z" \
    --volume "$REPO_ROOT/prometheus/rules:/etc/prometheus/rules:ro,Z" \
    --entrypoint promtool \
    "$PROMETHEUS_IMAGE" "$@"
}

run_promtool check config /cfg/prometheus.yml
run_promtool check rules /cfg/rules/gpu-alerts.yml
run_promtool test rules /cfg/tests/gpu-alerts.test.yml
