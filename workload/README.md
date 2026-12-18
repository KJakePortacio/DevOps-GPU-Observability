# Day 3 workload tools

The Task 1 TensorFlow GPU image project is not present in this checkout's neighboring repositories or documentation. `run-phases.sh` therefore requires `WORKLOAD_IMAGE` to name a TensorFlow GPU image already available to Podman on the host.

## Host run

Run from the repository root. Keep the laptop on AC power and leave its power profile unchanged until the phases finish.

```bash
export WORKLOAD_IMAGE='your-local-tensorflow-gpu-image'
workload/run-phases.sh
python3 workload/analyze.py
```

The runner checks the Prometheus readiness endpoint and exporter metrics endpoint before starting. It writes phase epochs to `evidence/day3-phases.csv` and host details to `evidence/day3-environment.txt`. It reads GPU temperature from the exporter at the start of each phase and every 10 seconds, stops the active container if temperature exceeds 85 °C, and marks an interrupted or aborted phase in the CSV.

Default phase durations can be changed with `PHASE_A_SECONDS` through `PHASE_E_SECONDS`; optional phase F uses `PHASE_F_SECONDS`. Defaults are A idle 120 s, B hold 120 s, C steady 180 s, D heavy 180 s, E stopped 60 s, and F prealloc 60 s. Set `RUN_PREALLOC=1` to enable F. `STEADY_DUTY` defaults to 50 percent. `HOLD_SIZE`, `STEADY_SIZE`, `HEAVY_SIZE`, and `PREALLOC_SIZE` set matrix widths; the runner caps each at 8192.

`load.py` enables TensorFlow memory growth for hold, steady, and heavy. Prealloc deliberately leaves TensorFlow's default allocator behavior in place. The heavy phase uses three 8192 × 8192 float32 matrices at most (768 MiB of matrix storage, before TensorFlow runtime and workspace overhead); the actual VRAM peak is TBD (measured) on the host [verify].

## Analysis and collector comparison

`analyze.py` reads phase epochs, excludes the first 15 seconds, and queries Prometheus at each phase end. It writes `evidence/day3-phase-summary.md` and `evidence/day3-phase-summary.json`. It reports no data clearly and never emits GPU UUID labels.

`scripts/compare-fields.sh` uses Python's standard library to fetch the `etc/` listing and `default-counters.csv` from NVIDIA/dcgm-exporter tag 4.10.0, then compares configured names to the Day 1 raw metric families. Exact names are separated from uncertain literal-prefix matches. Run it where the GitHub API is reachable:

```bash
scripts/compare-fields.sh
```
