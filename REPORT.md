# GPU Observability Report

**Status:** Day 7 clean-clone validation completed on 2026-12-22 (Asia/Manila) from commit `3471881`. Day 3 phases A–E, live memory/idle/exporter-down alert evidence, image scans, and clean-clone runtime evidence are recorded. GitHub Actions run [51066896830](https://github.com/KJakePortacio/DevOps-GPU-Observability/actions/runs/51066896830) passed for commit `4bbf6ad`.

## 1. Environment

The test host is a Fedora 44 laptop with an NVIDIA GeForce RTX 3050 6GB Laptop GPU. Full command output is in [docs/environment.md](docs/environment.md).

| Property | Value |
| --- | --- |
| OS | Fedora release 44 |
| Kernel | `7.3.8-200.fc44.x86_64` |
| Chassis | Laptop |
| Secure Boot | Enabled |
| Container runtime | Podman 5.8.11 |
| NVIDIA driver | 620.85.02 |
| CUDA UMD | 13.5 |
| GPU memory | 6144 MiB |
| NVIDIA Container Toolkit | 1.20.2 |
| CDI spec | `/etc/cdi/nvidia.yaml`, version 0.7.0 |

The CDI device list includes `nvidia.com/gpu=all`. On 2026-12-16, a CUDA base container using that CDI device successfully ran `nvidia-smi` and showed the RTX 3050. No SELinux denials were observed during that test. CDI generation reported missing X11, Vulkan, and MPS paths; these were not needed for the headless GPU-access check.

## 2. DCGM, DCGM Exporter and nvtop

**DCGM** is NVIDIA's host-level GPU management and telemetry framework. It supports monitoring, health checks, diagnostics, configuration, accounting, APIs, and command-line tools. In this stack, DCGM runs inside DCGM Exporter; the Day 1 log records successful DCGM and NVML initialization. See NVIDIA's [DCGM overview](https://docs.nvidia.com/datacenter/dcgm/latest/user-guide/).

**DCGM Exporter** selects DCGM fields, exposes them in Prometheus text format at `/metrics`, and lets Prometheus scrape those samples. Prometheus scrapes `dcgm-exporter:9400` over the compose network; the host diagnostic port is bound to `127.0.0.1:9400`. Prometheus stores history for Grafana dashboards and alert rules. The running image is `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless`; the Day 1 capture contains 15 metric families listed in [evidence/day1-metric-inventory.md](evidence/day1-metric-inventory.md). See NVIDIA's [DCGM Exporter reference](https://docs.nvidia.com/datacenter/dcgm/latest/reference/command-line-reference/dcgm-exporter.html).

**nvtop** is a local, interactive GPU process monitor, useful for checking current utilization, memory, temperature, power, and processes while a workload runs. It is useful for immediate host-side inspection; it does not provide this stack's retained history or alerting. See the [nvtop project](https://github.com/Syllo/nvtop). Version 3.4.0 was installed on the host on 2026-12-22. The [nvtop-under-load capture](evidence/screenshots/nvtop-under-load.png) shows the RTX 3050 under the heavy workload at 100% GPU utilization and 78 °C, below the runner's 85 °C safety stop.

The [Day 3 collector comparison](evidence/day3-collectors-vs-exposed.md) compares the 27 active default collector rows from exporter tag 4.10.0 against the Day 1 capture. It lists exact matches and configured fields absent from that capture without treating absence as proof of hardware-wide lack of support.

The exporter log says DCP profiling is unsupported on this GPU and records skipped PROF fields. Those metrics provide more specific engine, SM, tensor-pipe, and memory-interface activity signals than the device-level utilization ratio; see NVIDIA's [profiling metric overview](https://docs.nvidia.com/datacenter/dcgm/latest/learn/modules/profiling.html). The exact fields absent from the Day 1 capture are listed in Section 7.

## 3. Metrics that matter

The Day 1 raw scrape is a baseline, not a controlled workload result. The metrics below use the units encoded in the exposed family names and are grouped by the operational question they help answer.

### Is the GPU doing work?

- `DCGM_FI_DEV_GPU_UTIL_RATIO` is a coarse activity ratio over the sample interval. A nonzero value indicates that GPU work was active during part of that interval; it does not say how many SMs were occupied, which instruction pipes were active, or whether the workload saturated compute. The exporter log says the more specific PROF activity fields are unsupported on this card.
- `DCGM_FI_DEV_MEMORY_UTIL_RATIO` helps distinguish a memory-active phase from one with little observed memory activity. It is a utilization signal, not a byte count.
- `DCGM_FI_DEV_ENC_UTIL_RATIO` and `DCGM_FI_DEV_DEC_UTIL_RATIO` show whether video encode or decode engines are active, useful for AI pipelines that include media ingest or output.

### Is GPU memory filling up?

- `DCGM_FI_DEV_FB_USED_BYTES` tracks allocated framebuffer memory. A sustained increase during model load or inference can reveal rising device-memory pressure before an out-of-memory failure. Values are bytes; the phase summary converts them to MiB for readability.

### Is the GPU power- or thermally-limited?

- `DCGM_FI_DEV_BOARD_POWER_WATTS` gives instantaneous board-power samples; `DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL` is a cumulative counter. The analysis derives average watts from the counter increase over each phase window, which provides a second power estimate.
- `DCGM_FI_DEV_GPU_TEMP_CELSIUS` tracks GPU temperature during each phase and is also used by the phase runner's 85 °C safety stop.
- `DCGM_FI_DEV_SM_CLOCK_HERTZ` and `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ` show core and memory clock behavior. A change alongside higher temperature or power can help explain a phase, but clock values alone do not prove a throttle condition. The summary converts them to MHz.

### Measured phase table

The host run completed phases A–E without a temperature abort. Prometheus and the exporter both used 5-second intervals. The table shows average / maximum during each analysis window, after excluding its first 15 seconds; energy-derived power is the window average. The machine-readable values and phase windows are in [evidence/day3-phase-summary.json](evidence/day3-phase-summary.json), with the generated table in [evidence/day3-phase-summary.md](evidence/day3-phase-summary.md).

| Metric | A idle | B loaded idle | C steady | D heavy | E stopped¹ |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPU utilization (ratio, avg / max) | 0.0000 / 0.0000 | 0.0000 / 0.0000 | 0.8509 / 0.9400 | 0.9970 / 1.0000 | 0.2222 / 1.0000 |
| Framebuffer used (MiB, avg / max) | 7.7 / 7.7 | 351.4 / 387.6 | 412.0 / 413.6 | 1734.4 / 1819.6 | 410.3 / 1819.6 |
| Board power (W, avg / max) | 10.08 / 10.23 | 3.79 / 9.91 | 42.82 / 45.90 | 63.27 / 64.76 | 21.91 / 64.38 |
| Energy-derived average power (W) | 6.80 | 5.83 | 46.96 | 70.56 | 17.95 |
| GPU temperature (°C, avg / max) | 57.7 / 58.0 | 56.0 / 57.0 | 70.0 / 73.0 | 70.7 / 71.0 | 58.6 / 70.0 |
| SM clock (MHz, avg / max) | 1110 / 1110 | 296 / 1110 | 1546 / 1650 | 1426 / 1635 | 1219 / 1597 |
| Memory clock (MHz, avg / max) | 7001 / 7001 | 1033 / 7001 | 6601 / 7001 | 7001 / 7001 | 7001 / 7001 |
| Memory utilization (ratio, avg / max) | 0.0000 / 0.0000 | 0.0000 / 0.0000 | 0.6085 / 0.6500 | 0.8567 / 1.0000 | 0.1711 / 0.7700 |
| GPU-utilization samples | 21 | 21 | 33 | 33 | 9 |

Loading the model raised average framebuffer use from 7.7 MiB to 351.4 MiB while utilization remained zero. Steady inference averaged 0.8509 GPU utilization at the configured 50% duty. Heavy inference averaged 0.9970 utilization, 1734.4 MiB framebuffer use, and 63.27 W board power; its maximum observed temperature was 71 °C. The highest temperature across all phases was 73 °C, below the runner's 85 °C stop threshold.

¹ Phase E includes a shutdown transition. A direct range query found three consecutive samples at E+15 through E+25 seconds still at 100% utilization, 1819.6 MiB framebuffer use, and 64.384 W. At E+30 seconds, utilization was zero, framebuffer use was 7.7 MiB, and board power was about 9.9 W. The phase E average and maximum therefore include this short carryover and should not be read as steady idle; the samples alone do not establish its cause.

### What each phase proved

- **Phase A, idle:** utilization averaged 0.0000, framebuffer use was 7.7 MiB, board power averaged 10.08 W, and temperature averaged 57.7 °C. This is the measured resting baseline before setting alert thresholds.
- **Phase B, model loaded with no requests:** framebuffer use rose to 351.4 MiB average (387.6 MiB maximum) while utilization remained at 0.0000. This validates the framebuffer metric and shows why allocated memory plus low utilization is observable, while also exposing the false positive for an idle loaded server.
- **Phase C, steady inference at 50% duty:** utilization averaged 0.8509; board power averaged 42.82 W and energy-derived power averaged 46.96 W. The measured workload was substantially active, so low GPU utilization can separate it from an allocated-and-idle state on this host.
- **Phase D, heavy inference:** utilization peaked at 1.0000, board power peaked at 64.76 W (63.27 W average) against the 60 W reference cap, energy-derived power averaged 70.56 W, and temperature peaked at 71 °C. This shows the power estimates can differ and the recorded temperature stayed below the 85 °C stop threshold.
- **Phase E, stopped:** by E+30 seconds, framebuffer use returned to 7.7 MiB and board power to about 9.9 W, with utilization at zero. The recorded transition confirms release by that sample, though it does not establish why utilization and allocation persisted through E+25 seconds.

No alert was expected to fire in phases A–E; the exporter-down, memory, and allocated-but-idle alert demos are in Section 6.

## 4. Stack architecture and pinned versions

The stack is defined in [compose.yaml](compose.yaml). Prometheus scrapes dcgm-exporter:9400 over the shared observability network at 5-second intervals. Grafana reads Prometheus at http://prometheus:9090. Prometheus and Grafana use named data volumes; config and dashboard bind mounts use SELinux :Z relabeling. Published service ports bind to 127.0.0.1.

| Component | Image tag | Digest |
| --- | --- | --- |
| DCGM Exporter | 4.8.0-4.10.0-distroless | sha256:6cb85cec88759cd5c71565db2dc9b77588ab3a43981bdc87ac5258589bdee1ed |
| Prometheus | v3.13.6-distroless | sha256:87693aa00ec4c4460b9ee0d24ae687a456c6c05a3969a6ef094e5252789fd1e7 |
| Grafana | 13.3.3 | sha256:0446304a3080a17bd1a795e37471547791d04ca3a72f40279013202e04a61e64 |

Prometheus was upgraded to `v3.13.6-distroless` on 2026-12-23 after the running API and image digest were verified. Grafana `13.3.3` was started on the host on 2026-12-23, and the smoke test reports the expected version with all checks passing. The user completed the dashboard/Alerts UI review. The exporter is already on the latest upstream image.

The exporter receives the CDI device nvidia.com/gpu=all, which passes the host GPU device nodes into the container without making it privileged. The compose comment says SYS_ADMIN is needed by DCGM to open perf-event file descriptors for hardware-counter collection. The exporter uses label=disable so SELinux does not block access to NVIDIA driver device files. Removing SYS_ADMIN has not been tested. The Grafana admin password comes from ignored .env; .env.example is only a template.

The 2026-12-21 Trivy 0.69.3 baseline had 198 HIGH findings and zero CRITICAL. The final 2026-12-23 scan after the Prometheus and Grafana upgrades reports 141 HIGH and zero CRITICAL. HIGH counts also fell for the unchanged exporter; Trivy did not report its database version, so the total decrease cannot be attributed solely to the two image upgrades. See [scans/SUMMARY.md](scans/SUMMARY.md) and [scans/TRIAGE.md](scans/TRIAGE.md).

| Image | Baseline HIGH | Current HIGH | CRITICAL | Review |
| --- | ---: | ---: | ---: | --- |
| DCGM Exporter | 26 | 23 | 0 | Pin unchanged; scan delta may reflect an unreported database version. |
| Prometheus | 22 | 12 | 0 | Upgraded from `v3.13.5` to `v3.13.6-distroless`; current scan delta also reflects an unreported database version. |
| Grafana | 150 | 106 | 0 | Upgraded from `13.3.2` to `13.3.3`; scan delta also reflects an unreported database version. |

The CI workflow uses actions/checkout@v6, matching the Task 1 workflow. Network access was unavailable to confirm a full action commit SHA, so the major tag remains in use.

## 5. Dashboard

The provisioned [GPU Overview dashboard](grafana/dashboards/gpu-overview.json) is a per-device view selected by the gpu multi-select variable. The four stat panels show current GPU utilization, framebuffer used / allocatable memory, one-minute energy-derived power, and GPU temperature. The time series add GPU utilization, used memory in MiB plus percent of allocatable memory, board power beside the energy-derived estimate, temperature, SM and memory clocks, and memory activity.

| Panel | Query | Why it matters | Limitation on this card |
| --- | --- | --- | --- |
| GPU utilization (stat) | DCGM_FI_DEV_GPU_UTIL_RATIO | Quick view of recent device activity. | Coarse kernel-active-time proxy; it does not count active SMs. |
| Memory used / allocatable (stat) | FB_USED_BYTES / (FB_USED_BYTES + FB_FREE_BYTES) | Shows the share of currently allocatable framebuffer memory. | Reserved framebuffer memory is excluded from the denominator. |
| Power (stat) | rate(DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL[1m]) | One-minute energy-derived watts give a smoothed power estimate. | It can differ from the instantaneous board-power gauge. |
| Temperature (stat) | DCGM_FI_DEV_GPU_TEMP_CELSIUS | Quick view of recent device temperature. | The card exposes device temperature, not hotspot or component temperatures. |
| GPU utilization time series | DCGM_FI_DEV_GPU_UTIL_RATIO | Shows device kernel-active time as the available proxy for SM utilization on this card. | It does not measure active SMs; PROF SM activity is not exposed. |
| GPU memory time series | Used bytes / 1048576 and 100 × used / (used + free) | Shows used memory in MiB and percent of allocatable memory in use. | Reserved memory is excluded from the percentage denominator. |
| Power time series | Energy counter rate and DCGM_FI_DEV_BOARD_POWER_WATTS | Compares smoothed energy-derived watts with board-power samples. | In loaded phase B the averages were 5.83 W derived and 3.79 W from the board gauge, a 53.7% difference; the energy-derived estimate is primary. |
| GPU temperature time series | DCGM_FI_DEV_GPU_TEMP_CELSIUS | Shows temperature changes during workload phases. | Only device temperature is exposed on this card. |
| GPU clocks | DCGM_FI_DEV_SM_CLOCK_HERTZ and DCGM_FI_DEV_MEMORY_CLOCK_HERTZ | Provides clock context for activity and power changes. | Clock rates alone do not prove a throttle condition. |
| Memory utilization | DCGM_FI_DEV_MEMORY_UTIL_RATIO | Adds a memory-activity ratio beside allocated framebuffer bytes. | It is not a capacity or allocated-byte measurement. |

The memory stat thresholds now turn yellow at 0.70 and red at 0.85, matching GPUMemoryNearFull. The temperature stat red threshold is 85 °C, matching GPUHighTemperature. The panel descriptions name their corresponding alerts. Dashboard JSON and static validation passed in the clean clone. Live memory, allocated-but-idle, and exporter-down firing evidence is recorded in Section 6; temperature and XID remain synthetic-only.

Dashboard provisioning is documented in [grafana/provisioning/dashboards/dashboards.yml](grafana/provisioning/dashboards/dashboards.yml); the datasource UID is prometheus-gpu-stack. The dashboard JSON uses schemaVersion 38. The idle and under-load captures are available at [evidence/screenshots/dashboard-idle.png](evidence/screenshots/dashboard-idle.png) and [evidence/screenshots/dashboard-under-load.png](evidence/screenshots/dashboard-under-load.png); both were visually reviewed and show no GPU UUID.

## 6. Alert rules

The five rules are in [prometheus/rules/gpu-alerts.yml](prometheus/rules/gpu-alerts.yml). [prometheus/tests/gpu-alerts.test.yml](prometheus/tests/gpu-alerts.test.yml) contains named scenarios, including the revised idle-rule startup control and short-hold control. Prometheus config, rule checks, and synthetic rule tests passed in GitHub Actions and the Day 7 clean clone before the 2026-12-23 idle-rule revision; the user reran `scripts/promtool.sh` after the revision and confirmed all checks passed, then restarted Prometheus and confirmed all five alert names loaded. The previous idle expression also fired during the guarded memory fill. `DCGMExporterDown` fired during its planned stop. Temperature and XID were not forced live.

| Alert | Expression | What it catches | What it misses | Example false positive | Would-have-paged scenario (test name) | Live demo evidence |
| --- | --- | --- | --- | --- | --- | --- |
| GPUMemoryNearFull | used / (used + free) > 0.85 for 2m | Sustained high use of allocatable VRAM. | Slow growth that remains below 85%. | A framework pre-allocates 90% of VRAM. | memory_would_have_paged | [Firing screenshot](evidence/screenshots/alert-memory-near-full.png) and [watcher CSV](evidence/day5-alerts-memory.csv); observed fraction 0.9105 |
| GPUAllocatedButIdle | `min_over_time(used[10m]) > 184256024.38` and `count_over_time(used[10m]) >= 120` and `avg_over_time(util[10m]) < 0.05` for 1m | Memory stays allocated above T while GPU-utilization activity remains near zero for about 10 minutes. | Copy-bound work on this card: the copy loop coincided with 100% host GPU utilization; application intent is not visible. | A loaded inference server waits for traffic. | `stalled_copy_bound_job` (synthetic); live allocate-and-sleep fallback | [Firing screenshot](evidence/screenshots/alert-stall-firing.png) and [rerun watcher CSV](evidence/day7-alert-stall-rerun.csv); pending at 13:39:41Z, firing at 13:40:41Z, inactive observed at 13:49:41Z |
| GPUHighTemperature | GPU temperature > 85 °C for 5m | Sustained high device temperature. | Brief spikes and hotspot temperatures unavailable from this metric. | A transient spike that lasts less than 5m. | temperature_would_have_paged | Not demonstrable live on this card |
| DCGMExporterDown | up for job dcgm-exporter is 0 or its GPU utilization metric is absent for 1m | A failed exporter scrape or missing GPU telemetry. | Incorrect samples while the exporter remains reachable. | A planned restart lasting at least 1m. | exporter_down_would_have_paged | [Firing screenshot](evidence/screenshots/alert-exporter-down.png) and [watcher CSV](evidence/day5-alerts-exporter-down.csv) |
| GPUXidError | `DCGM_FI_DEV_XID_ERROR != 0` | A nonzero XID field, if the exporter exposes it. | This card's capture does not expose XID; other silent faults may not create a sample. | A benign XID or a nonzero counter that persists. | xid_would_have_paged | Not demonstrable live on this card |

The idle threshold T is half of Day 3 phase B's average 351.440476 MiB: 175.720238 MiB, or 184256024.38 bytes. The rule uses the minimum memory value over 10 minutes and requires 120 samples, close to a complete window at the configured 5-second scrape interval. A stalled job and a loaded server waiting for requests look the same in these GPU metrics; distinguishing them requires an application-level signal. Day 3 phase C used 412.0 MiB on average and phase D used 1734.4 MiB; the 0.85 allocatable-memory threshold leaves room for framework and CUDA context use on this 6 GB card, while the requested 0.95 level is not safely reachable for this demo. Day 3 phase C and D average GPU utilization were 0.8509 and 0.9970; the measured phase maximum temperature was 73.0 °C. The separate temperature-threshold capture records a 97 °C slowdown threshold, so the 85 °C rule remains unchanged.

Live memory, idle, and exporter-down demos are documented in [docs/alert-demos.md](docs/alert-demos.md). On 2026-12-22, the previous idle expression and `GPUMemoryNearFull` fired during a guarded allocation that reached a maximum observed 0.9105 fraction of allocatable framebuffer memory; `DCGMExporterDown` fired during its planned stop. During the revised copy-loop check, `nvidia-smi` showed 100% GPU utilization while the loop ran, so this card's utilization signal cannot validate detection of a copy-bound stall. The revised rule fired during the allocate-and-sleep fallback: the rerun watcher recorded pending at 13:39:41Z, firing at 13:40:41Z, and an inactive state at 13:49:41Z, within one 5-second polling interval of its last firing sample. The redacted firing screenshot is in `evidence/screenshots/alert-stall-firing.png`. The rule result establishes that average utilization was below 0.05 while firing, though a separate exact query value was not saved. Thermal and XID alerts are promtool-only because deliberate heating is unsafe and the configured XID field was absent from the Day 1 capture.

## 7. Real GPU vs mock vs datacenter hardware

| What a mock stack could show | What the RTX 3050 laptop GPU showed | What requires datacenter hardware to test |
| --- | --- | --- |
| A future mock NVML setup could feed synthetic temperature or XID values and exercise alert handling. No mock profile is implemented in this repository. | Day 1 inventory: DCGM_FI_DEV_BOARD_POWER_WATTS, DCGM_FI_DEV_DEC_UTIL_RATIO, DCGM_FI_DEV_ENC_UTIL_RATIO, DCGM_FI_DEV_FB_CAPACITY_BYTES, DCGM_FI_DEV_FB_FREE_BYTES, DCGM_FI_DEV_FB_RESERVED_BYTES, DCGM_FI_DEV_FB_USED_BYTES, DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL, DCGM_FI_DEV_GPU_TEMP_CELSIUS, DCGM_FI_DEV_GPU_UTIL_RATIO, DCGM_FI_DEV_MEMORY_CLOCK_HERTZ, DCGM_FI_DEV_MEMORY_UTIL_RATIO, DCGM_FI_DEV_PCIE_REPLAY_TOTAL, DCGM_FI_DEV_SM_CLOCK_HERTZ, and DCGM_FI_DEV_VGPU_LICENSE_STATUS. | Hardware-specific availability and behavior of PROF activity fields, ECC, XID, throttle reasons, multi-GPU monitoring, and NVLink. |

The [Day 3 collector comparison](evidence/day3-collectors-vs-exposed.md) compares all 27 active default collector rows at exporter tag 4.10.0 with the Day 1 capture. It finds no prefix-only matches; 11 configured fields had no exact or prefix match in that capture. The comparison does not establish that each field is unsupported on all GeForce devices. In particular, the default XID field is named `DCGM_FI_DEV_XID_ERROR`; it is not exposed in the Day 1 capture. The XID alert and synthetic test use that configured name. The exporter log explains five skipped PROF fields as unsupported DCP profiling. No datacenter GPU or mock profile was tested in this project.

## 8. Obstacle log

| Date | Symptom | Cause | Fix / outcome |
| --- | --- | --- | --- |
| 2026-12-16 | `podman compose up -d` failed. | `docker-compose` was selected and the Podman socket was inactive. | Installed `podman-compose`. |
| 2026-12-16 | Prometheus could not read its config bind mount. | SELinux labeling on files under the home directory blocked container reads. | Added `:z` relabeling to bind mounts; the current compose file uses `:Z`. |
| 2026-12-16 | Grafana crash-looped. | Dashboard mount path conflicted with the Grafana data volume. | Moved the dashboard mount under `/etc/grafana/dashboards` and updated provisioning. |
| 2026-12-16 | Grafana login failed after fresh volume initialization. | The admin user was not explicitly set. | Set `GF_SECURITY_ADMIN_USER`. |
| 2026-12-16 | Port 3000 was already in use. | Stale `docker-proxy` processes remained from an earlier compose run. | Stopped the identified processes. |
| 2026-12-16 | Prometheus exporter target was down. | The exporter listened on loopback and could not be reached over the container network. | Changed the exporter binding; it is now attached to the shared compose network. |
| 2026-12-16 | Exporter returned a 749.673 W power sample. | Cause is unknown; the value did not reproduce in the follow-up cross-check. | Recorded it as an unexplained outlier; do not use it as a normal operating value. |
| 2026-12-17 | Port 3000 was already in use on stack restart. | A stale `rootlessport` process remained after Grafana stopped. | Stopped the identified process and restarted Grafana. |
| 2026-12-17 | Grafana crashed during provisioning. | Grafana 13 rejected the dashboard's previous string datasource references. | Updated dashboard references to the datasource UID format and added datasource provisioning fields; the worklog records successful Explore queries afterward. |
| 2026-12-22 | Live memory demo did not report `GPUMemoryNearFull`. | The running Prometheus, started on 2026-12-19, still had three older alert rules loaded although the repository contained five. The framebuffer fraction reached 0.9105, but the current rule was not loaded. | Restarted Prometheus without removing its data volume; its API then reported all five current rules. The repeat demo later recorded `GPUMemoryNearFull` and `GPUAllocatedButIdle` firing; see Section 6 evidence. |
| 2026-12-22 | Fresh-clone `podman compose up -d` could not connect to `/run/user/1000/podman/podman.sock`. | `podman compose` selected Docker Compose as its external provider, but the rootless Podman API socket was not active. | Made a Podman-compatible compose path available; all three services then started. The README documents rootless socket activation for Docker Compose and the direct `podman-compose` option. |
| 2026-12-23 | Secure Boot signing details could not be fully identified. | `mokutil --sb-state` reports enabled; `modinfo -F signer nvidia` reports `fedora_1796056145_61a02713`, and `akmod-nvidia-620.85.02-1.fc44.x86_64` is installed. No DER key file was found under `/etc/pki/akmods/certs/`, so MOK enrollment could not be checked with the usual akmods certificate path. | Recorded the observed signer and package state in [docs/environment.md](docs/environment.md). The driver and GPU were working in the recorded environment, but the signing and enrollment procedure is unknown and is not inferred. |

Detailed dated notes are in [docs/worklog.md](docs/worklog.md). Time lost was not recorded for these obstacles.

## 9. Reproduce from scratch

Clean-clone reproduction completed on 2026-12-22 from commit `3471881` in `/tmp/gpu-observability-day7.sRDCyk`. The commands and results below record that run.

Prerequisites: a supported NVIDIA driver; NVIDIA Container Toolkit installed; the NVIDIA CDI spec generated at /etc/cdi/nvidia.yaml and refreshed after driver changes; Podman with a working compose provider; and Python 3 for the local validation scripts. The host must have the NVIDIA GPU accessible through CDI. This repo's exporter service uses label=disable because the NVIDIA device files otherwise conflict with SELinux confinement; bind-mounted Prometheus and Grafana configuration uses :Z.

1. Clone this repository and enter the gpu-observability-stack directory. The Day 7 clone was at commit `3471881`.
2. Copy .env.example to .env and replace GRAFANA_ADMIN_PASSWORD with a private, non-placeholder password. Keep .env out of Git.
3. Ensure a working compose provider is available. On the tested Fedora host, `podman compose` selected Docker Compose and initially failed because the rootless Podman socket was absent. To keep using that provider, start the socket with `systemctl --user enable --now podman.socket`, then run `podman compose up -d`. The installed direct provider can also be run with `podman-compose up -d`.
4. Open Prometheus at http://127.0.0.1:9090, Grafana at the port selected by GRAFANA_PORT (3001 in the checked-in example), and exporter metrics at http://127.0.0.1:9400/metrics.
5. Run scripts/promtool.sh on the host to check config, rules, and rule tests. Run python3 scripts/validate-dashboard.py and python3 -m json.tool grafana/dashboards/gpu-overview.json for static dashboard checks.

In the clean clone, all three containers were running, Prometheus showed the DCGM Exporter target at 1/1 UP, and Grafana loaded the provisioned GPU Overview dashboard with current samples. `scripts/promtool.sh` passed config validation, found all five rules, and passed the synthetic rule tests. The dashboard validator, JSON parse, and `podman compose config` also exited successfully. The running service references and resolved image digests matched [VERSIONS.md](VERSIONS.md). Screenshots are [day7-clean-clone-targets.png](evidence/screenshots/day7-clean-clone-targets.png) and [day7-clean-clone-gpu-overview.png](evidence/screenshots/day7-clean-clone-gpu-overview.png). Image scan results are recorded in Section 4. GitHub Actions run [51066896830](https://github.com/KJakePortacio/DevOps-GPU-Observability/actions/runs/51066896830) passed for commit `4bbf6ad`.
