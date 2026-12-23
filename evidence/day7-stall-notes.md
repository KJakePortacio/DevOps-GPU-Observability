# Day 7 allocated-but-idle alert notes

## Copy-bound check

- Date: 2026-12-23 (Asia/Manila; exact wall-clock time was not recorded)
- Workload: `load.py --mode stall --gib 1.5 --duration 30`
- Host observation: `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv -l 2`
- Before and after the workload: 0% utilization, 8 MiB used.
- During the copy loop: 100% utilization, 1696 MiB used across the observed samples.
- Result: the copy-bound loop does not provide a low-utilization stall signal on this host. Use the planned allocate-and-sleep fallback to demonstrate `GPUAllocatedButIdle`; do not claim that this rule detects the copy-bound stall.

## Allocate-and-sleep alert demo

- Date: 2026-12-23 (Asia/Manila)
- Workload: allocate-and-sleep fallback (`--mode fill --gib 1.5`); the exact command and end time were not included with the saved evidence.
- Watcher: `evidence/day7-alert-stall-retry.csv`; it recorded `GPUAllocatedButIdle` pending at `2026-12-23T13:07:09Z` and firing at `2026-12-23T13:08:09Z`. The alert's `activeAt` value was `2026-12-23T13:07:06.365833362Z`.
- The watcher continued to record the alert as firing through `2026-12-23T13:17:10Z` (last row). It records active states only, so it does not prove when the alert resolved.
- Screenshot: `evidence/screenshots/alert-stall-firing.png`. It shows only `GPUAllocatedButIdle` firing; the displayed alert value is 201,713,254 bytes and its active duration is 2m 14.187s.
- Query values: the screenshot provides the rule result, but a separate `avg_over_time(DCGM_FI_DEV_GPU_UTIL_RATIO[10m])` result and query timestamp were not saved.
- Result: the revised rule fired during the allocate-and-sleep fallback. This demonstrates allocated-but-idle detection, not detection of a copy-bound stall. Resolution and the separate utilization query value remain unverified.

## Clean rerun

- Watcher: `evidence/day7-alert-stall-rerun.csv` recorded `GPUAllocatedButIdle` pending at `2026-12-23T13:39:41Z` (`activeAt` `2026-12-23T13:39:36.365833362Z`), firing at `13:40:41Z`, and inactive at `13:49:41Z`.
- The last firing sample was at `13:49:36Z`; the next 5-second poll observed the alert absent and logged `inactive`. Resolution was therefore observed within that polling interval.
- Screenshot: `evidence/screenshots/alert-stall-firing.png` is from the rerun, shows `GPUAllocatedButIdle` firing with a displayed value of 201,713,254 bytes, and has its UUID label redacted.
- Query: the firing rule result establishes that the 10-minute average utilization was below 0.05 at evaluation time. The separate query output and exact average value were not saved.
- Result: the revised rule fired and then became inactive. This demonstrates allocated-but-idle detection; it does not demonstrate copy-bound stall detection.
