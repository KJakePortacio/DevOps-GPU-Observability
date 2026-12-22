# Screenshots

Existing captures:

- `dashboard-idle.png` and `dashboard-under-load.png` show the GPU Overview without a GPU UUID.
- `grafana-explore.png` shows a Prometheus query in Grafana Explore. The GPU UUID in its hover tooltip has been covered with a redaction label.
- `prometheus-targets.png` shows the DCGM Exporter target as UP.
- `day7-clean-clone-targets.png` shows the DCGM Exporter target at 1/1 UP from a fresh clone.
- `day7-clean-clone-gpu-overview.png` shows the provisioned GPU Overview dashboard and live samples from a fresh clone.
- `alert-memory-near-full.png` shows `GPUMemoryNearFull` firing at 0.9105; the GPU UUID label is redacted. `GPUAllocatedButIdle` is also firing in the same capture.
- `alert-exporter-down.png` shows `DCGMExporterDown` firing; no GPU UUID is present.
- `nvtop-under-load.png` shows nvtop during the heavy PyTorch workload.

No live screenshot is required for temperature or XID; those cases use synthetic promtool tests. Watcher output is recorded in `evidence/day5-alerts-memory.csv` and `evidence/day5-alerts-exporter-down.csv`.
