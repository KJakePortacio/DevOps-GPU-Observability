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
| 2026-12-21 (Asia/Manila) | Drafted Day 5 alert rules, promtool scenarios, watcher, and demo guide | Used the Day 3 phase B framebuffer average for the idle threshold, kept temperature alert at 85 °C based on the recorded slowdown temperature, and aligned the dashboard memory and temperature stat thresholds. At drafting time, host promtool and live alert runs were still pending. |
| 2026-12-21 (Asia/Manila) | Drafted Day 6 scan/CI tooling and completed report and README sections | Added a Trivy archive scan wrapper, validation workflow, repository instructions, and Day 5/6 report entries. At drafting time, image scans and CI were still pending. |
| 2026-12-21 (Asia/Manila) | Collected scan and alert watcher outputs | Trivy 0.69.3 JSON reports and `scans/SUMMARY.md` were generated for all three pinned images: 26 HIGH / 0 CRITICAL for DCGM Exporter, 22 / 0 for Prometheus, and 150 / 0 for Grafana. All HIGH finding records list a fixed version; triage is in `scans/TRIAGE.md`. The three Day 5 alert CSVs contain headers only, so no alert samples or memory peak were captured and no live firing is verified. No new alert screenshots are present. |
| 2026-12-22 (Asia/Manila) | Checked the pushed GitHub Actions workflow | Run 50787675072 completed successfully for commit `cefe487`; Prometheus checks and tests, dashboard validation, and compose rendering passed. At that time, live alert evidence and clean-clone reproduction were still pending; later entries record their completion. |
| 2026-12-22 (Asia/Manila) | Completed the Day 3 exporter collector comparison | Compared the 27 active default collector rows from exporter tag 4.10.0 against Day 1 families using exact names and literal prefixes; saved the downloaded CSV and comparison report under `evidence/`. The report explicitly avoids inferring support from missing fields. |
| 2026-12-22 (Asia/Manila) | Installed nvtop and attempted the Day 5 memory alert demo | Installed nvtop 3.4.0. The guarded 4.8 GiB fill ran for four minutes and returned normally; the observed framebuffer-use fraction peaked at 0.9105. No alert row was recorded because the running Prometheus had only three older rules loaded, so this is not evidence that the current memory alert fired. |
| 2026-12-22 (Asia/Manila) | Reloaded and validated current Prometheus alert rules | Corrected the XID alert and synthetic inputs to use the configured singular field `DCGM_FI_DEV_XID_ERROR`. `scripts/promtool.sh` passed config, five-rule, and synthetic-test checks. Restarted Prometheus without removing its data volume; its API now reports all five repository rules. The 4.8 GiB demo's peak was 0.9105, but a live alert firing still needs a repeat with the current rules loaded. |
| 2026-12-22 (Asia/Manila) | Reviewed screenshot evidence | Dashboard and Prometheus target captures are clear of GPU UUIDs. Covered the UUID visible in the Grafana Explore hover tooltip in the current screenshot file. At this review point, alert-page and nvtop screenshots were still pending; later entries record their completion. |
| 2026-12-22 (Asia/Manila) | Captured live alert firings | The memory watcher recorded `GPUMemoryNearFull` and `GPUAllocatedButIdle` firing during the guarded allocation, with peak allocatable framebuffer use 0.9105. The exporter-down watcher recorded `DCGMExporterDown` firing. Added Prometheus Alerts screenshots for memory and exporter-down; redacted the GPU UUID in the memory screenshot. The file named `nvtop-under-load.png` is a Grafana screenshot, not nvtop, and must be replaced. |
| 2026-12-22 (Asia/Manila) | Verified nvtop-under-load screenshot | Replaced the incorrectly named dashboard image with an nvtop terminal capture during heavy inference. It shows the GPU at 100% utilization and 78 °C, below the 85 °C safety limit. |
| 2026-12-22 (Asia/Manila) | Completed Day 7 clean-clone verification | Cloned commit `3471881` to `/tmp/gpu-observability-day7.sRDCyk`, configured an ignored `.env`, and started all three services after resolving the compose-provider/socket mismatch. Prometheus showed the exporter target at 1/1 UP; the provisioned GPU Overview dashboard displayed current samples. Promtool config/rule/test checks, dashboard validation, JSON parsing, and compose rendering passed. Running image digests matched `VERSIONS.md`; fresh-clone screenshots were added to `evidence/screenshots/`. |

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
- Pending: Optional cachehold phase F was not included in the A–E run. The Day 3 nvtop screenshot/comparison, live alert demos, and clean-clone verification remain open.
- Next: Capture nvtop during a safe heavy workload, then complete live alert demos with all five Prometheus rules loaded.

### 2026-12-19 (Asia/Manila) — Day 4 dashboard

- Done: Replaced the prior dashboard with the provisioned GPU Overview panels and `gpu` selector; added the `gpu-observability` provider and static validator. Compared the Day 3 loaded-phase power averages and made the energy-derived series primary because phase B differed from the board gauge by more than 15%. Updated Section 5 and the datacenter comparison in Section 7 of `REPORT.md`. The dashboard idle and under-load screenshots are now present in `evidence/screenshots/` and were visually reviewed without a visible UUID.
- Blocked: A fresh clone has not verified provisioning and query behavior independently. The pinned-image promtool and current static dashboard checks are still to be run for Day 5/6 changes.
- Next: Run the static checks, then continue with alert tests and host demos.

### 2026-12-21 (Asia/Manila) — Day 5 alerts

- Done: Replaced the initial three rules with five documented rules; added synthetic positive, boundary, false-positive, short-spike, and restart scenarios; added the 5-second alert watcher and live-demo steps. Used the measured Day 3 phase B framebuffer average for the idle threshold. Aligned the memory and temperature stat thresholds and named those alerts in the panel descriptions.
- Done: Live memory and exporter-down alert evidence was captured on 2026-12-22 after Prometheus loaded all five current rules. `GPUMemoryNearFull` and `GPUAllocatedButIdle` fired during the memory fill; `DCGMExporterDown` fired during the planned exporter stop. The separate idle CSV remains header-only because the idle alert was captured by the memory watcher.
- Not demonstrated live: The temperature alert was not forced on this laptop, and the configured XID metric was absent from the Day 1 capture. Both remain covered by synthetic promtool tests.

### 2026-12-21 (Asia/Manila) — Day 6 scans and report

- Done: Read the Task 1 scan script and workflow in /home/kjake/Documents/Code/DevOps/layer-demo/tf-demo; added this repo's pinned-image Trivy wrapper and GitHub validation workflow; updated README, report sections 4–7 and 9, and the screenshot/scan notes. Dashboard JSON/validator, Bash syntax/ShellCheck, YAML parsing, and Python source checks passed; yamllint is not installed.
- Done: Trivy scan results and triage are recorded. GitHub Actions run 50787675072 passed for commit `cefe487`. Day 7 clean-clone validation passed from commit `3471881`; the report, screenshot index, README, worklog, and clean-clone screenshots now record the result.
- Done: GitHub Actions run 51066896830 passed for the pushed report/evidence commit `4bbf6ad`.
- Pending: Create and push the `v1.0` tag after the final report update passes CI.
