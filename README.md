# GPU Observability Stack
Author: Khristian Jake Portacio

Date: 2026-12-16

A stack for collecting and reviewing GPU workload observability data with Prometheus and Grafana.

## Status

- 2026-12-16: Foundation complete. GPU visible inside container; DCGM Exporter serving 15 metric families.
- 2026-12-17: Pinned compose stack running. Prometheus scraping exporter; Grafana Explore returning GPU series.

## Project contents

- `compose.yaml`, `.env.example`, and `VERSIONS.md` — stack definition with pinned image digests and version tracking
- `prometheus/` — scrape config, alert rules, and rule tests
- `grafana/` — provisioning (datasource, dashboard provider) and dashboard JSON
- `workload/` — workload image notes and phase script (pending)
- `scans/` and `evidence/` — baseline scan outputs and collected evidence
- `docs/` — environment notes and worklog
- `REPORT.md` — observability report

## Getting started

Prerequisites: NVIDIA driver, `nvidia-container-toolkit`, CDI spec generated at `/etc/cdi/nvidia.yaml`.

```bash
git clone <repo>
cd gpu-observability-stack
cp .env.example .env        # set GRAFANA_ADMIN_PASSWORD
# If port 3000 is already in use, set GRAFANA_PORT=3001 in .env
podman-compose up -d
```

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000 by default; change `GRAFANA_PORT` in `.env` if needed
- DCGM Exporter metrics: http://127.0.0.1:9400/metrics
