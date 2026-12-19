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
| 2026-12-18 (Asia/Manila) | Replaced and ran the Day 3 workload with the Task 1 PyTorch inference image | Added offline sentiment inference and allocator modes, host phase runner, Prometheus analyzer, and collector comparison script; redacted six pre-existing full GPU UUID values. Completed phases A–E and analyzed Prometheus data; evidence is in `evidence/day3-*`. No phase exceeded the 85 °C stop threshold. |

### 2026-12-16 (Asia/Manila)

- Done: Recorded the raw metric inventory, UUID-redacted evidence, environment notes, and exporter/power collection attempts.
- Blocked: Collection shell could not access Podman's runtime directory, the system bus, or the NVIDIA driver; live exporter logs, image digest, and power values were unavailable.
- Next: 2026-12-17 — pinned compose stack.

### 2026-12-17 (Asia/Manila)

- Done: All images pinned to tag@digest; compose stack on named network; prometheus.yml validated; Grafana 13 provisioning fixed; GPU series confirmed in Explore.
- Blocked: Grafana port 3000 conflict (stale rootlessport) required manual kill on each restart.
- Next: 2026-12-18 — workload phases and metric characterisation.

### 2026-12-18 (Asia/Manila)

- Done: Added `workload/load.py`, `workload/run-phases.sh`, `workload/analyze.py`, `scripts/compare-fields.sh`, and the report. The Task 1 repository at `/home/kjake/Documents/Code/DevOps/layer-demo/tf-demo` supplied the model ID/revision, baked cache, Python path/entrypoint, and image tag. Redacted six full GPU UUID values from existing evidence files. Completed A–E on AC power with `tf-after` (`sha256:673e2cc9a1b575d0fd84f43d0b728f8f28f5d771af1eb0bc110b3d3e27c20d15`); temperature peaked at 73 °C, below the 85 °C stop threshold. The phase summary and measured results are recorded in `evidence/day3-phase-summary.md` and `REPORT.md`.
- Observation: The stopped phase E includes a short transition: GPU utilization remained at 1.0 through E+25 seconds and was zero by E+30 seconds. The recorded samples do not establish the cause, so phase E is described as a transition rather than steady idle.
- Pending: Optional cachehold phase F was not included in the A–E run. The collector comparison still needs GitHub API access; dashboard validation, alert tests, nvtop comparison, and clean-clone verification also remain open.
- Next: Complete the collector comparison where GitHub API access is available, then continue the remaining validation items.

### 2026-12-19 (Asia/Manila) — Day 4 dashboard

- Done: Replaced the prior dashboard with the provisioned GPU Overview panels and `gpu` selector; added the `gpu-observability` provider and static validator. Compared the Day 3 loaded-phase power averages and made the energy-derived series primary because phase B differed from the board gauge by more than 15%. Updated Section 5 and the datacenter comparison in Section 7 of `REPORT.md`. `python3 scripts/validate-dashboard.py` passed and `python3 -m json.tool grafana/dashboards/gpu-overview.json` parsed successfully.
- Blocked: This environment cannot inspect the host GPU, Podman, Prometheus, or Grafana. Dashboard rendering, returned data, schema migration on Grafana 13.3.2, and idle/under-load screenshots remain unverified.
- Next: On the host, apply the provisioning change, open the dashboard, verify panels and datasource, then capture idle and under-load screenshots with no UUID visible.
