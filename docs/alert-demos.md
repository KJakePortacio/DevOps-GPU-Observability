# Day 5 alert demos

Run these from the repository root on the GPU host. Start the watcher before each workload or exporter change. It samples Prometheus every 5 seconds and appends only alert name, state, active time, timestamp, and the `gpu` label to the matching CSV. Prometheus alert labels can include a GPU UUID; crop that value out of screenshots before saving them.

Before a demo, verify that Prometheus loaded all five current rules:

```bash
curl -s http://127.0.0.1:9090/api/v1/rules | python3 -c 'import json,sys; print(", ".join(r["name"] for g in json.load(sys.stdin)["data"]["groups"] for r in g["rules"]))'
```

The output should include `GPUMemoryNearFull`, `GPUAllocatedButIdle`, `GPUHighTemperature`, `DCGMExporterDown`, and `GPUXidError`. If not, run `podman-compose restart prometheus` and check again. The 2026-12-22 rerun with all five rules loaded recorded `GPUMemoryNearFull` and `GPUAllocatedButIdle` firing.

## 1. Exporter down

Expected time: about 3 to 4 minutes, including the 2-minute stop.

```bash
python3 scripts/watch-alerts.py --duration 240 --label exporter-down &
watcher_pid=$!
podman compose stop dcgm-exporter
sleep 120
podman compose start dcgm-exporter
wait "$watcher_pid"
```

Expected: `DCGMExporterDown` becomes pending and then firing after it has remained down for about 1 minute. The 2026-12-22 run recorded the alert firing; its screenshot is `evidence/screenshots/alert-exporter-down.png`, and watcher rows are in `evidence/day5-alerts-exporter-down.csv`.

## 2. Memory near full

Expected time: about 4 minutes of fill time, plus model startup. Start at 4.8 GiB; if the workload guard refuses the allocation, reduce `--gib` by 0.1 and retry. The guard requires at least 0.5 GiB of free memory after the requested allocation.

```bash
python3 scripts/watch-alerts.py --duration 420 --label memory &
watcher_pid=$!
podman run --rm \
  --device nvidia.com/gpu=all \
  --security-opt=label=disable \
  --volume "$PWD/workload:/work:ro,Z" \
  --entrypoint python \
  "${WORKLOAD_IMAGE:-tf-after}" \
  /work/load.py --mode fill --duration 240 --gib 4.8
wait "$watcher_pid"
```

The 2026-12-22 fill reached a maximum observed fraction of 0.9105 of allocatable framebuffer memory. The initial attempt occurred before the current rules were loaded; the rerun with all five rules loaded recorded `GPUMemoryNearFull` firing.

```promql
max_over_time((DCGM_FI_DEV_FB_USED_BYTES / (DCGM_FI_DEV_FB_USED_BYTES + DCGM_FI_DEV_FB_FREE_BYTES))[4m:])
```

Expect `GPUMemoryNearFull` to fire after 2 minutes only if the recorded peak exceeds 0.85. A fill held for several minutes can also satisfy `GPUAllocatedButIdle`; the rerun recorded both alerts firing. The redacted Prometheus **Alerts** screenshot is `evidence/screenshots/alert-memory-near-full.png`; watcher samples are in `evidence/day5-alerts-memory.csv`.

## 3. Allocated but idle

Expected time: about 20 to 22 minutes. A recent active workload can keep the 15-minute average above 0.05 until those samples age out; allow about 16 minutes after the last busy interval, then the rule needs another 1 minute to fire.

```bash
python3 scripts/watch-alerts.py --duration 1320 --label idle &
watcher_pid=$!
podman run --rm \
  --device nvidia.com/gpu=all \
  --security-opt=label=disable \
  --volume "$PWD/workload:/work:ro,Z" \
  --entrypoint python \
  "${WORKLOAD_IMAGE:-tf-after}" \
  /work/load.py --mode hold --duration 1200
wait "$watcher_pid"
```

Expected: `GPUAllocatedButIdle` fires after allocated framebuffer stays above the Day 3 threshold while the 15-minute average GPU utilization is below 0.05. This hold can run in the background during Part B. Take a cropped Prometheus **Alerts** page screenshot as `evidence/screenshots/alert-allocated-idle.png`. Watcher rows go to `evidence/day5-alerts-idle.csv`.

## 4. Temperature and XID

Do not heat the laptop to force a temperature alert. This card did not expose an XID metric in the Day 1 capture. Temperature and XID are covered by the synthetic `promtool test rules` cases only; do not record or claim a live alert screenshot for them.
