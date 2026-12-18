# Day 3 GPU workload phase summary

Generated: 2026-12-18T13:46:37+00:00

Prometheus scrape interval: `5s`. Exporter collect interval recorded for the latest run: `DCGM_EXPORTER_COLLECT_INTERVAL=5000 (from podman inspect)`.
The first 15 seconds of each phase are excluded. Sample count is the number of Prometheus GPU utilization samples in the remaining window (maximum across returned GPU series).

Values are average / maximum over each phase window. Energy-derived watts is one window-average value: `increase(DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL) / window_seconds`.

| Metric | Unit | A: idle (no container) | B: model loaded, no inference | C: steady inference (50% duty) | D: heavy inference (batch=64, seq=512) | E: stopped (no container) |
| --- | --- | --- | --- | --- | --- | --- |
| GPU utilization | ratio (0–1) | 0.0000 / 0.0000 | 0.0000 / 0.0000 | 0.8509 / 0.9400 | 0.9970 / 1.0000 | 0.2222 / 1.0000 |
| Framebuffer used | MiB | 7.7 / 7.7 | 351.4 / 387.6 | 412.0 / 413.6 | 1734.4 / 1819.6 | 410.3 / 1819.6 |
| Board power | W | 10.08 / 10.23 | 3.79 / 9.91 | 42.82 / 45.90 | 63.27 / 64.76 | 21.91 / 64.38 |
| GPU temperature | °C | 57.7 / 58.0 | 56.0 / 57.0 | 70.0 / 73.0 | 70.7 / 71.0 | 58.6 / 70.0 |
| SM clock | MHz | 1110 / 1110 | 296 / 1110 | 1546 / 1650 | 1426 / 1635 | 1219 / 1597 |
| Memory clock | MHz | 7001 / 7001 | 1033 / 7001 | 6601 / 7001 | 7001 / 7001 | 7001 / 7001 |
| Memory utilization | ratio (0–1) | 0.0000 / 0.0000 | 0.0000 / 0.0000 | 0.6085 / 0.6500 | 0.8567 / 1.0000 | 0.1711 / 0.7700 |
| Energy-derived average power | W | 6.80 | 5.83 | 46.96 | 70.56 | 17.95 |
| Sample count | samples | 21 | 21 | 33 | 33 | 9 |

## Phase windows

| Phase | Description | Start epoch | End epoch | Analysis window | Samples |
| --- | --- | ---: | ---: | ---: | ---: |
| A | idle (no container) | 1797600835 | 1797600955 | 105 s | 21 |
| B | model loaded, no inference | 1797600955 | 1797601076 | 106 s | 21 |
| C | steady inference (50% duty) | 1797601076 | 1797601256 | 165 s | 33 |
| D | heavy inference (batch=64, seq=512) | 1797601256 | 1797601438 | 167 s | 33 |
| E | stopped (no container) | 1797601438 | 1797601498 | 45 s | 9 |

No GPU UUID labels are included in this report.
