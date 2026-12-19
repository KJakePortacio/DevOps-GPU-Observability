# GPU Observability Report

**Status:** Progress report as of 2026-12-18 (Asia/Manila). Day 3 workload phases A–E were completed and measured. Remaining work is marked pending; no alert results are inferred.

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

**DCGM Exporter** selects DCGM fields, exposes them in Prometheus text format at `/metrics`, and lets Prometheus scrape those samples. This project scrapes `127.0.0.1:9400` through the exporter and stores history in Prometheus for Grafana dashboards and alert rules. The running image is `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless`; the Day 1 capture contains 15 metric families listed in [evidence/day1-metric-inventory.md](evidence/day1-metric-inventory.md). See NVIDIA's [DCGM Exporter reference](https://docs.nvidia.com/datacenter/dcgm/latest/reference/command-line-reference/dcgm-exporter.html).

**nvtop** is a local, interactive GPU process monitor, useful for checking current utilization, memory, temperature, power, and processes while a workload runs. It is useful for immediate host-side inspection; it does not provide this stack's retained history or alerting. See the [nvtop project](https://github.com/Syllo/nvtop). Installation and a live comparison with Prometheus remain pending.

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

## 4. Stack architecture and pinned versions

The stack is defined in [compose.yaml](compose.yaml). Prometheus scrapes `dcgm-exporter:9400` over the shared `observability` network at a 5-second interval. Grafana reads Prometheus at `http://prometheus:9090`. Prometheus and Grafana use named data volumes; configuration and dashboard bind mounts use SELinux `:Z` relabeling. Published service ports bind to `127.0.0.1`.

| Component | Image tag | Digest |
| --- | --- | --- |
| DCGM Exporter | `4.8.0-4.10.0-distroless` | `sha256:6cb85cec88759cd5c71565db2dc9b77588ab3a43981bdc87ac5258589bdee1ed` |
| Prometheus | `v3.13.5` | `sha256:aafa9d694e6a883c02db516d9f6e5b84e14195f49a2a6456a4cca815edda72b9` |
| Grafana | `13.3.2` | `sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101` |

Tags and digests were recorded on 2026-12-17 in [VERSIONS.md](VERSIONS.md). The recorded rationale is to use the current Prometheus 3.13 LTS patch, select a supported Grafana patch old enough to meet the 14-day rule, and pin the resolved image digests. The DCGM Exporter tag had been re-pushed upstream; the digest was updated to the value resolved on 2026-12-17.

The exporter receives the CDI GPU device. Its `SYS_ADMIN` capability is documented in the compose file as needed by DCGM to open perf-event file descriptors for hardware-counter collection. `label=disable` is documented there as allowing access to NVIDIA driver device files that SELinux otherwise confines. These are container-scoped settings; their necessity should be revisited if the collection requirements change.

The Grafana admin password is supplied through `.env`; `.env.example` is a template and `.env` is ignored by Git. Prometheus configuration validation with `promtool check config` is recorded in [docs/worklog.md](docs/worklog.md). The worklog also records that all three services were running, the exporter target was UP, and the corrected `DCGM_FI_DEV_GPU_UTIL_RATIO` query returned a series in Prometheus and Grafana Explore.

## 5. Dashboard

The provisioned [GPU Overview dashboard](grafana/dashboards/gpu-overview.json) is a per-device view selected by the `gpu` multi-select variable. The four stat panels show current GPU utilisation, framebuffer used / allocatable memory, one-minute energy-derived power, and GPU temperature. Three required time series show kernel-active-time utilization, memory used versus allocatable memory, and power; the Context row adds temperature, SM and memory clocks, and DCGM memory activity. The views make activity, memory pressure, power, thermal state, and clock changes visible together during a workload.

| Panel | Query | Why it matters | Limitation on this card |
| --- | --- | --- | --- |
| GPU utilisation (stat) | `DCGM_FI_DEV_GPU_UTIL_RATIO{gpu=~"$gpu"}` | Quick view of recent device activity. | Coarse kernel-active-time proxy; does not count active SMs. |
| Memory used / allocatable (stat) | `DCGM_FI_DEV_FB_USED_BYTES / (DCGM_FI_DEV_FB_USED_BYTES + DCGM_FI_DEV_FB_FREE_BYTES)` | Shows how much currently allocatable framebuffer memory is used. | Reserved framebuffer memory is excluded from the denominator. |
| Power (stat) | `rate(DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL{gpu=~"$gpu"}[1m])` | One-minute energy-derived watts give a smoothed power estimate. | It can differ from the instantaneous board-power gauge; this is not an independent power sensor. |
| Temperature (stat) | `DCGM_FI_DEV_GPU_TEMP_CELSIUS{gpu=~"$gpu"}` | Quick view of recent device temperature. | The card exposes this device temperature metric, not hotspot or per-component temperatures. |
| GPU utilisation (kernel-active time) | A: `DCGM_FI_DEV_GPU_UTIL_RATIO`; B: `DCGM_FI_PROF_SM_ACTIVE` | Compares the available proxy with the direct SM activity metric where supported. | `GPU_UTIL_RATIO` only indicates that a kernel was running during the sample window. `PROF_SM_ACTIVE` is not exposed on this card. |
| GPU memory | A: `DCGM_FI_DEV_FB_USED_BYTES`; B: `DCGM_FI_DEV_FB_USED_BYTES + DCGM_FI_DEV_FB_FREE_BYTES` | Tracks used framebuffer memory alongside allocatable memory (capacity minus reserved). | The allocatable line excludes reserved memory and does not represent total physical capacity. |
| Power | A: `rate(DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL[1m])`; B: `DCGM_FI_DEV_BOARD_POWER_WATTS` | Compares the smoothed energy-derived estimate with board-power samples. | On Day 3, loaded phase B averaged 5.83 W derived versus 3.79 W from the board gauge (53.7% above the gauge); phases C and D differed by 9.7% and 11.5%. The energy-derived series is primary because phase B exceeded the 15% rule. |
| GPU temperature | `DCGM_FI_DEV_GPU_TEMP_CELSIUS` | Shows temperature changes through workload phases. | Only the exposed device temperature is available on this card. |
| GPU clocks | `DCGM_FI_DEV_SM_CLOCK_HERTZ`; `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ` | Provides operating-clock context for activity and power changes. | Clock rates do not directly indicate utilization or throttling. |
| Memory utilisation (DCGM_FI_DEV_MEMORY_UTIL_RATIO) | `DCGM_FI_DEV_MEMORY_UTIL_RATIO` | Adds a memory-activity ratio beside the framebuffer byte count. | It is not a memory-capacity or allocated-byte measurement. |

`grafana/provisioning/dashboards/dashboards.yml` declares the `gpu-observability` file provider in the “GPU Observability” folder and loads files from `/etc/grafana/dashboards`, the path mounted read-only by `compose.yaml`. The datasource provisioning file remains unchanged and fixes the Prometheus datasource UID to `prometheus-gpu-stack`. Every panel query and the GPU variable reference that UID, so a clean clone connects the dashboard to the provisioned datasource instead of depending on an automatically assigned UID. The provider checks for file updates every 30 seconds and allows UI updates.

To update the dashboard, edit it in Grafana, export the dashboard JSON, replace `grafana/dashboards/gpu-overview.json`, and run `python3 scripts/validate-dashboard.py`. Run `python3 -m json.tool grafana/dashboards/gpu-overview.json` to check JSON formatting. The dashboard uses existing schemaVersion 38 as a legacy baseline; safe migration in the pinned Grafana 13.3.2 image is **[verify]** on the host. Live panel rendering, query results, and idle/under-load screenshots are **[verify]** on the host; they were not checked in this static-only environment. The `[align with Day 5 alert rules]` descriptions are reminders for the later threshold review; actual alignment is **[verify]** when the Day 5 rules are reviewed.

**Idle screenshot placeholder:** `evidence/dashboard-idle.png`<br>
UUID must not be visible

**Under-load screenshot placeholder:** `evidence/dashboard-under-load.png`<br>
UUID must not be visible

## 6. Alert rules

Three rules currently exist in [prometheus/rules/gpu-alerts.yml](prometheus/rules/gpu-alerts.yml):

| Rule | Current condition | Status |
| --- | --- | --- |
| `GpuHighTemperature` | Temperature above 85 °C for 2 minutes | Configured; threshold rationale and test pending. |
| `GpuHighUtilization` | GPU utilization ratio above 0.95 for 5 minutes | Configured; workload validation and test pending. |
| `GpuFramebufferNearFull` | Free framebuffer / total capacity below 0.05 for 2 minutes | Configured; test and threshold review pending. |

The framebuffer rule uses total capacity as its denominator. Because capacity includes reserved memory, this is not identical to the plan's candidate expression based on used / (used + free); review the intended headroom calculation before treating the rule as final. The temperature threshold also needs to be checked against this GPU's slowdown temperature.

The file [prometheus/tests/gpu-alerts.test.yml](prometheus/tests/gpu-alerts.test.yml) is still a placeholder. No promtool rule-test results or live alert demonstrations are recorded. Rule rationales, negative tests, and evidence of alerts firing remain to be completed.

## 7. Real GPU vs mock vs datacenter hardware

| Mock stack | RTX 3050 evidence | Datacenter hardware |
| --- | --- | --- |
| A mock NVML profile has not been implemented. | The RTX 3050 is visible in a container and exposes the 15 metric families listed in Section 3 and the metric inventory. | No datacenter GPU was available for this work. |
| No mock-only XID or temperature demonstrations have been run. | The exporter reports DCP profiling unsupported. Profiling fields are skipped; the captured output also lacks XID, throttle-reason, and ECC metrics. | PROF fields, ECC, XID behavior, multi-GPU behavior, and NVLink remain unverified here. |

The absence of a field in this capture should not be read as verification of its behavior on datacenter hardware.

On a supported datacenter GPU, panel (a) would use `DCGM_FI_PROF_SM_ACTIVE` for direct SM activity in place of the available-card proxy. Panel (c) may show different power behaviour; compare the board-power gauge with the energy-derived series on that device before choosing the primary series.

### Metric families absent from the Day 1 capture

This list comes only from [evidence/day1-metric-inventory.md](evidence/day1-metric-inventory.md) and its raw metrics source. The Day 1 exporter log was reviewed: it explains that DCP profiling is unsupported and logs five skipped PROF fields. It does not state a cause for the other absent families.

- `DCGM_FI_PROF_*`: not exposed. The log reports DCP profiling unsupported for this GPU and skips `DCGM_FI_PROF_GR_ENGINE_UTIL_RATIO`, `DCGM_FI_PROF_TENSOR_UTIL_RATIO`, `DCGM_FI_PROF_DRAM_UTIL_RATIO`, `DCGM_FI_PROF_PCIE_TX_BYTES_PER_SECOND`, and `DCGM_FI_PROF_PCIE_RX_BYTES_PER_SECOND`.
- XID error metrics: not present in the Day 1 inventory; cause `[verify]`.
- Throttle-reason metrics: not present in the Day 1 inventory; cause `[verify]`.
- ECC metrics: not present in the Day 1 inventory; cause `[verify]`.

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

Detailed dated notes are in [docs/worklog.md](docs/worklog.md). Time lost was not recorded for these obstacles.

## 9. Reproduce from scratch

**Pending clean-clone verification.** The README currently describes these prerequisites and startup steps:

1. Install a working NVIDIA driver and `nvidia-container-toolkit`.
2. Generate the NVIDIA CDI spec at `/etc/cdi/nvidia.yaml`.
3. Clone the repository and enter its directory.
4. Copy `.env.example` to `.env` and set a non-placeholder `GRAFANA_ADMIN_PASSWORD`.
5. Run `podman-compose up -d`.

The running stack and exporter target have been checked in the current working environment, but a fresh clone has not yet been used to verify the README procedure, dashboard provisioning, image digests, and alert tests end to end.
