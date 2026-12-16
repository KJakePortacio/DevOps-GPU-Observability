# Component versions

Record the pinned versions used by this stack here.

| Component | Version | Digest | Notes |
| --- | --- | --- | --- |
| Prometheus | `v3.13.5` | `sha256:aafa9d694e6a883c02db516d9f6e5b84e14195f49a2a6456a4cca815edda72b9` | 3.13 LTS line; replaces v3.4.1 (not LTS, no deliberate pin). |
| Grafana | `13.3.2` | `sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101` | Security support until 2027-07-20; replaces 12.0.2 (EOL 2026-02). |
| DCGM Exporter | `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless` | `sha256:5da8030ff0bb5774d37f8de2898523ca52f40943e376994c67b653b05d60dfcb` | DCGM 4.8.0, distroless. Confirmed running image matches plan pin (Day 1, 2026-12-16). |
| NVIDIA Container Toolkit | `1.20.2` (RPM 1.20.2-1) | — | Detected on host; not pinned by this stack. |
| Workload image | `nvcr.io/nvidia/cuda:12.4.1-base-ubi9` | — | CUDA 12.4.1, UBI 9 base; used for CDI GPU access test. |

## Version pin rationale

- Prometheus and Grafana were previously recorded as `v3.4.1` and `12.0.2` — versions that were present in the scaffold but not deliberately chosen. Both are replaced here with current, supported releases resolved to digest.
- Grafana 12.0 reached end-of-life for security fixes in February 2026. 13.3.2 was released 2026-11-24 and is over two weeks old at time of pin.
- Prometheus 3.13.5 is the current patch on the 3.13 LTS line.

## Day 1 exporter findings (2026-12-16)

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

Root cause: the RTX 3050 Laptop GPU does not support DCGM DCP profiling (field IDs 1001–1010). These are NvLink/high-end-datacenter metrics. No action required; the 15 collected families cover all metrics available on this hardware.

### Slow-refresh observation
Default DCGM collection interval is ~30 s. Without `DCGM_EXPORTER_COLLECT_INTERVAL` set, scraping at 5 s intervals returns repeated values. Fixed in compose via `DCGM_EXPORTER_COLLECT_INTERVAL=5000` (ms).

### 749.673 W reading (evidence/raw-metrics/day1-metrics-raw.txt)
`DCGM_FI_DEV_BOARD_POWER_WATTS` reported 749.673 W in the first raw capture. The value did not reproduce in subsequent runs (values tracked nvidia-smi at ~8–3 W). Treated as an unexplained one-off. If 749 W reappears on exporter restart, log as an obstacle.

### power.limit [N/A]
`nvidia-smi --query-gpu=power.limit` returns `[N/A]` on this laptop GPU despite the nvidia-smi table showing a 60 W cap. No power-limit metric or panel will be built. Energy-derived average watts require a ≥1 min window at the 5 s refresh rate; defer to load testing.
