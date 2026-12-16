# Worklog

Record setup decisions, configuration changes, workload runs, and observations. Use local time and include the timezone for timed events.

| Date/time | Activity | Outcome / notes |
| --- | --- | --- |
| 2026-12-16 | Initial scaffold and documentation templates created | Runtime configuration and workload phase script remain pending. |
| 2026-12-16 (Asia/Manila) | Tested GPU access in Podman container via CDI | `podman run --rm --device nvidia.com/gpu=all --security-opt=label=disable nvcr.io/nvidia/cuda:12.4.1-base-ubi9 nvidia-smi` succeeded. RTX 3050 6GB visible inside container; driver 620.85.02, CUDA UMD 13.5. No SELinux denials. |
| 2026-12-16 (Asia/Manila) | Started dcgm-exporter; captured day 1 baseline metrics | `dcgm-exporter:4.8.0-4.10.0-distroless` running on `127.0.0.1:9400`. 15 `DCGM_FI` metric lines, 15 `# HELP` entries. Raw output saved to `evidence/raw-metrics/day1-metrics-raw.txt`. |
| 2026-12-16 (Asia/Manila) | Configured Prometheus, Grafana, and compose stack | `compose.yaml` written; Prometheus `v3.4.1` scraping `localhost:9400`; Grafana `12.0.2` provisioned with datasource and GPU overview dashboard; alert rules defined for temp, utilization, and framebuffer. |
| 2026-12-16 (Asia/Manila) | Brought up full stack with podman-compose | All three containers running: `dcgm-exporter`, `prometheus`, `grafana`. Prometheus target `dcgm-exporter` health=up. Grafana reachable at `localhost:3000`. Fixed SELinux `user_home_t` bind-mount issue (`:z`), dashboard/data volume path conflict, stale `docker-proxy` on port 3000, and dcgm-exporter loopback binding. Final networking: bridge mode with `host.containers.internal`; dcgm-exporter bound to `0.0.0.0:9400`. |

### Day 1 (2026-12-16, Asia/Manila)

- Done: Recorded the raw metric inventory, UUID-redacted evidence, environment notes, and exporter/power collection attempts.
- Blocked: This collection shell could not access Podman’s runtime directory, the system bus, or the NVIDIA driver; live exporter logs, image digest, and power values were unavailable.
- Next: Day 2, pinned compose stack.
