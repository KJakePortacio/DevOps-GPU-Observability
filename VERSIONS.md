# Component versions

Record the pinned versions used by this stack here.

| Component | Tag | Digest | Pinned on | Notes |
| --- | --- | --- | --- | --- |
| Prometheus | `v3.13.6-distroless` | `sha256:87693aa00ec4c4460b9ee0d24ae687a456c6c05a3969a6ef094e5252789fd1e7` | 2026-12-23 | Prometheus 3.13.6 LTS; Docker Hub publishes the fixed release as a distroless image. Includes fixes for Go net/http, x/net, compression, gRPC, and UI issues listed in triage. |
| Grafana | `13.3.3` | `sha256:0446304a3080a17bd1a795e37471547791d04ca3a72f40279013202e04a61e64` | 2026-12-23 | Released 2026-12-08, meeting the 14-day age rule. Includes security fixes and an alerting bug fix; digest resolved with `skopeo inspect`. |
| DCGM Exporter | `4.8.0-4.10.0-distroless` | `sha256:6cb85cec88759cd5c71565db2dc9b77588ab3a43981bdc87ac5258589bdee1ed` | 2026-12-17 | Tag was re-pushed upstream between 2026-12-16 and 2026-12-17; digest updated. Previous digest: `sha256:5da8030f...` (2026-12-16 baseline capture). |
| NVIDIA Container Toolkit | `1.20.2` (RPM 1.20.2-1) | — | — | Detected on host; not pinned by this stack. |
| Workload image | `nvcr.io/nvidia/cuda:12.4.1-base-ubi9` | — | — | CUDA 12.4.1, UBI 9 base; used for CDI GPU access test. |

## Version pin rationale

- Prometheus and Grafana were previously recorded as `v3.4.1` and `12.0.2` — versions present in the initial configuration but not deliberately chosen. Both replaced with supported releases resolved to digest.
- Grafana 12.0 reached end-of-life for security fixes in February 2026. Grafana 13.3.3 is the latest patch meeting the 14-day age rule at the 2026-12-23 upgrade. The newer 13.3.4 release is too recent for that rule.
- Prometheus 3.13.6 is the 3.13 LTS patch selected for the first upgrade. Its Docker Hub image is published as `v3.13.6-distroless`; the plain `v3.13.6` tag is unavailable there. The pinned digest was resolved with `skopeo inspect` on 2026-12-23.
- DCGM Exporter tag `4.8.0-4.10.0-distroless` was re-pushed between 2026-12-16 and 2026-12-17. Digest updated to the 2026-12-17 resolved value; compose uses `tag@digest` to pin exactly.

## 2026-12-16 exporter findings

### Confirmed running image
`nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless` — digest confirmed above. Container hostname `cb088f2c9097` visible in metric labels.

### Skipped metrics (from evidence/day1-exporter.log)
The exporter logged one INFO and five WARN lines explaining the missing profiling, XID, and throttle fields:

```
INFO  Failed to query DCP profiling support: Profiling is not supported for this group of GPUs or GPU
WARN  Skipping configured metric: metric not enabled  field=DCGM_FI_PROF_GR_ENGINE_UTIL_RATIO      field_id=1001
WARN  Skipping configured metric: metric not enabled  field=DCGM_FI_PROF_TENSOR_UTIL_RATIO         field_id=1004
WARN  Skipping configured metric: metric not enabled  field=DCGM_FI_PROF_DRAM_UTIL_RATIO           field_id=1005
WARN  Skipping configured metric: metric not enabled  field=DCGM_FI_PROF_PCIE_TX_BYTES_PER_SECOND  field_id=1009
WARN  Skipping configured metric: metric not enabled  field=DCGM_FI_PROF_PCIE_RX_BYTES_PER_SECOND  field_id=1010
```

Root cause: the RTX 3050 Laptop GPU does not support DCGM DCP profiling (field IDs 1001–1010). No action required; the 15 collected families cover all metrics available on this hardware.

### Slow-refresh observation
Default DCGM collection interval is ~30 s. Fixed in compose via `DCGM_EXPORTER_COLLECT_INTERVAL=5000` (ms). Confirmed working on 2026-12-16: five-sample loop showed values changing across samples.

### 749.673 W reading (evidence/raw-metrics/day1-metrics-raw.txt)
Did not reproduce. Treated as unexplained one-off.

### power.limit [N/A]
`nvidia-smi --query-gpu=power.limit` returns `[N/A]` on this laptop GPU. No power-limit metric or panel will be built.
