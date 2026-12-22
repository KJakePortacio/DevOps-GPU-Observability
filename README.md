# GPU Observability Stack

Author: Khristian Jake Portacio
Date: 12-22-2026

This project collects NVIDIA GPU telemetry with DCGM Exporter, stores it in Prometheus, and presents dashboards and alert rules in Grafana. The measurements in the report come from an RTX 3050 6GB Laptop GPU; the image references for the observability services are pinned by tag and digest in compose.yaml and VERSIONS.md.

## Quick start

Prerequisites: a working NVIDIA driver, NVIDIA Container Toolkit with the CDI spec generated at /etc/cdi/nvidia.yaml, Podman, and a compose provider. Refresh the CDI spec after driver updates.

1. Clone the repository and enter its directory.
2. Copy .env.example to .env and replace GRAFANA_ADMIN_PASSWORD with a private password. Do not commit .env.
3. Start the services:

        podman compose up -d

On Fedora, `podman compose` may select Docker Compose as its external provider. If it reports that `/run/user/<uid>/podman/podman.sock` is missing, start the rootless Podman socket and retry:

        systemctl --user enable --now podman.socket
        podman compose up -d

If `podman-compose` is installed, `podman-compose up -d` is also available as a direct provider.

The checked-in example uses Grafana port 3001. If GRAFANA_PORT is unset, compose uses port 3000.

| Service | Local URL |
| --- | --- |
| Prometheus | http://127.0.0.1:9090 |
| Grafana | http://127.0.0.1:3001 (or the GRAFANA_PORT value) |
| DCGM Exporter metrics | http://127.0.0.1:9400/metrics |

Grafana uses username admin and the password set in .env. The GPU Overview dashboard is provisioned from the repository files.

## Validation and host tools

Run the static dashboard checks from the repository root:

        python3 scripts/validate-dashboard.py
        python3 -m json.tool grafana/dashboards/gpu-overview.json

On the GPU host, run the Prometheus checks through the digest-pinned image selected from compose.yaml:

        scripts/promtool.sh

The script checks Prometheus configuration, alert rules, and the synthetic rule tests. It requires Podman and the pinned image to be available. It does not contact the host GPU.

For live alert demonstrations, follow [docs/alert-demos.md](docs/alert-demos.md). For workload phases and workload-image details, see [workload/README.md](workload/README.md). The scan wrapper is [scripts/scan.sh](scripts/scan.sh); it scans the three pinned images and writes JSON and summary files after you run it on a host with those images and sufficient disk space.

## Repository layout

- compose.yaml and VERSIONS.md: service definitions and image pins
- prometheus/: scrape configuration, GPU alert rules, and promtool scenarios
- grafana/: datasource and dashboard provisioning plus GPU Overview JSON
- workload/: inference and allocator modes, Day 3 phase runner, and notes
- scripts/: promtool, scan, alert watcher, and dashboard validation helpers
- evidence/: Day 1 metric inventory, raw metrics, Day 3 summaries, screenshots, and live alert samples
- scans/: generated image scan reports and triage notes
- docs/: alert demo steps, environment notes, and worklog
- REPORT.md: measured results, architecture, alert rationale, and reproduction notes

## Evidence and limitations

The Day 1 metric inventory and raw scrape are under evidence/. Day 3 phase boundaries and the measured summary are in evidence/day3-phases.csv and evidence/day3-phase-summary.md. Dashboard screenshots are in evidence/screenshots/.

This card exposed device utilization, framebuffer bytes, temperature, board power, energy, clocks, encode/decode utilization, PCIe replay count, and vGPU license status. The Day 1 capture did not expose DCGM profiling, XID, throttle-reason, or ECC fields. The dashboard uses DCGM_FI_DEV_GPU_UTIL_RATIO as an activity proxy; it is not direct SM-active telemetry. Do not use this laptop to demonstrate a forced thermal alert. The XID and temperature alert scenarios are covered by synthetic promtool inputs only. Live memory, allocated-but-idle, and exporter-down alerts are documented in the report. A fresh-clone reproduction was completed on 2026-12-22; results and screenshots are recorded in REPORT.md and evidence/screenshots/.
