# Worklog

Record setup decisions, configuration changes, workload runs, and observations. Use local time and include the timezone for timed events.

| Date/time | Activity | Outcome / notes |
| --- | --- | --- |
| 2026-12-16 | Initial scaffold and documentation templates created | Runtime configuration and workload phase script remain pending. |
| 2026-12-16 (Asia/Manila) | Tested GPU access in Podman container via CDI | `podman run --rm --device nvidia.com/gpu=all --security-opt=label=disable nvcr.io/nvidia/cuda:12.4.1-base-ubi9 nvidia-smi` succeeded. RTX 3050 6GB visible inside container; driver 620.85.02, CUDA UMD 13.5. No SELinux denials. |
| 2026-12-16 (Asia/Manila) | Started dcgm-exporter; captured baseline metrics | `dcgm-exporter:4.8.0-4.10.0-distroless` running on `127.0.0.1:9400`. 15 `DCGM_FI` metric lines, 15 `# HELP` entries. Raw output saved to `evidence/raw-metrics/day1-metrics-raw.txt`. |
| 2026-12-16 (Asia/Manila) | Configured Prometheus, Grafana, and compose stack | `compose.yaml` written; Prometheus `v3.4.1` scraping `localhost:9400`; Grafana `12.0.2` provisioned with datasource and GPU overview dashboard; alert rules defined for temp, utilization, and framebuffer. |
| 2026-12-16 (Asia/Manila) | Brought up full stack with podman-compose | All three containers running: `dcgm-exporter`, `prometheus`, `grafana`. Prometheus target `dcgm-exporter` health=up. Grafana reachable at `localhost:3000`. Fixed SELinux `user_home_t` bind-mount issue (`:z`), dashboard/data volume path conflict, stale `docker-proxy` on port 3000, and dcgm-exporter loopback binding. |
| 2026-12-17 (Asia/Manila) | Re-pinned all images with digests; rewrote compose.yaml | Prometheus → v3.13.5, Grafana → 13.3.2, DCGM Exporter digest updated (tag re-pushed upstream). All images use `tag@digest` in compose. Named `observability` network added; all ports bound to 127.0.0.1; `cap_add: SYS_ADMIN` added with annotation. |
| 2026-12-17 (Asia/Manila) | prometheus.yml updated; validated with promtool | scrape_interval 5s; target changed to `dcgm-exporter:9400` on shared network. `promtool check config`: SUCCESS. |
| 2026-12-17 (Asia/Manila) | Grafana datasource provisioning fixed for Grafana 13 | Added `orgId: 1`, `timeInterval`, fixed uid. Dashboard JSON updated to use `{"type": "prometheus", "uid": "prometheus-gpu-stack"}` datasource reference format required by Grafana 13. |
| 2026-12-17 (Asia/Manila) | Stack confirmed up; GPU query verified | All three containers running. `DCGM_FI_DEV_GPU_UTIL_RATIO` returns series in both Prometheus and Grafana Explore. `hostname="dcgm-exporter"` confirmed in labels. |
| 2026-12-18 (Asia/Manila) | Prepared Day 3 workload and analysis tooling | Added TensorFlow workload modes, host phase runner, Prometheus analyzer, and collector comparison script; redacted six pre-existing full GPU UUID values. GPU-host runs and GitHub API comparison are pending; no Day 3 measurements were generated in this restricted execution environment. |

### 2026-12-16 (Asia/Manila)

- Done: Recorded the raw metric inventory, UUID-redacted evidence, environment notes, and exporter/power collection attempts.
- Blocked: Collection shell could not access Podman's runtime directory, the system bus, or the NVIDIA driver; live exporter logs, image digest, and power values were unavailable.
- Next: 2026-12-17 — pinned compose stack.

### 2026-12-17 (Asia/Manila)

- Done: All images pinned to tag@digest; compose stack on named network; prometheus.yml validated; Grafana 13 provisioning fixed; GPU series confirmed in Explore.
- Blocked: Grafana port 3000 conflict (stale rootlessport) required manual kill on each restart.
- Next: 2026-12-18 — workload phases and metric characterisation.

### 2026-12-18 (Asia/Manila)

- Done: Added `workload/load.py`, `workload/run-phases.sh`, `workload/analyze.py`, `scripts/compare-fields.sh`, Day 3 evidence placeholders, and the report draft. Redacted six full GPU UUID values from existing evidence files. Checked the Task 1 project in the sibling directory and documentation; it is not available here, so the runner requires `WORKLOAD_IMAGE`.
- Blocked: This environment cannot access the GPU, Podman, `nvidia-smi`, or the local stack. Shell network access is restricted, so no GPU phases, Prometheus queries, or GitHub API comparison were run. No measurements were invented.
- Next: Run the workload phases and analyzer on the Fedora host, then run the collector comparison where GitHub API access is available and replace the placeholders with captured evidence.
