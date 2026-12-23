# Day 5 alert demos

Run these from the repository root on the GPU host. Start the watcher before each workload or exporter change. It samples Prometheus every 5 seconds and appends alert name, state, active time, timestamp, and the `gpu` label to the matching CSV. When an alert it previously saw disappears from Prometheus' active-alert API, it appends one `inactive` row. Prometheus alert labels can include a GPU UUID; crop that value out of screenshots before saving them.

Before a demo, verify that Prometheus loaded all five current rules:

```bash
curl -s http://127.0.0.1:9090/api/v1/rules | python3 -c 'import json,sys; print(", ".join(r["name"] for g in json.load(sys.stdin)["data"]["groups"] for r in g["rules"]))'
```

The output should include `GPUMemoryNearFull`, `GPUAllocatedButIdle`, `GPUHighTemperature`, `DCGMExporterDown`, and `GPUXidError`. If not, run `podman-compose restart prometheus` and check again. The revised allocated-but-idle rule fired during the allocate-and-sleep fallback on 2026-12-23; the successful retry evidence is in `evidence/day7-alert-stall-retry.csv`.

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

## 3. Copy-bound stall and allocated-but-idle

The rule now requires memory to stay above the Day 3 threshold across a 10-minute lookback, at least 120 memory samples (the stack scrapes every 5 seconds), and a 10-minute average GPU-utilization ratio below 0.05. It still cannot tell a stalled job from an inference server waiting for requests.

First, run a 30-second copy-bound check. Keep this terminal open to watch the host's utilization and memory:

```bash
nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv -l 2
```

In another terminal, from the repository root:

```bash
podman run --rm \
  --device nvidia.com/gpu=all \
  --security-opt=label=disable \
  --volume "$PWD/workload:/work:ro,Z" \
  --entrypoint python \
  "${WORKLOAD_IMAGE:-tf-after}" \
  /work/load.py --mode stall --gib 1.5 --duration 30
```

Record the observed `nvidia-smi` utilization while the copy loop is running. If it stays near zero, run the 20-minute alert demo below with `--mode stall`. If it is high, record that this GPU-utilization signal counts copy-bound activity and use `--mode fill --gib 1.5 --duration 1200` as an allocate-and-sleep demonstration instead. On 2026-12-23, the copy loop coincided with 100% utilization and 1696 MiB used, so the fallback applies on this host.

The revised rule fired and then became inactive during the allocate-and-sleep fallback on 2026-12-23. The clean rerun is recorded in `evidence/day7-alert-stall-rerun.csv`; the earlier retry remains in `evidence/day7-alert-stall-retry.csv` for history.

Expected time: about 21 to 22 minutes. Start the watcher, then the workload, keeping the GPU otherwise idle:

```bash
python3 scripts/watch-alerts.py --duration 1500 --label stall-rerun --output evidence/day7-alert-stall-rerun.csv &
watcher_pid=$!
podman run --rm \
  --device nvidia.com/gpu=all \
  --security-opt=label=disable \
  --volume "$PWD/workload:/work:ro,Z" \
  --entrypoint python \
  "${WORKLOAD_IMAGE:-tf-after}" \
  /work/load.py --mode fill --gib 1.5 --duration 1200
wait "$watcher_pid"
```

Around minutes 11–12, query these in Prometheus Explore and record the returned values and query time:

```promql
min_over_time(DCGM_FI_DEV_FB_USED_BYTES[10m])
avg_over_time(DCGM_FI_DEV_GPU_UTIL_RATIO[10m])
```

For this host, the fallback command allocates 1.5 GiB and sleeps after loading the workload model. Keep the GPU otherwise idle. The alert should become pending after the memory history has filled, then fire after its additional 1-minute `for` period. Record the pending, firing, and inactive timestamps from `evidence/day7-alert-stall-rerun.csv`, save a cropped Prometheus **Alerts** screenshot as `evidence/screenshots/alert-stall-firing.png`, and add the Prometheus query values and observed timestamps to `evidence/day7-stall-notes.md`. Stop the workload if needed with Ctrl-C; it handles SIGINT and releases its allocations. The watcher should log `inactive` after memory is released. This demonstrates an allocated-but-idle signal; it does not demonstrate detection of a copy-bound stall on this card.

If it does not fire, check the utilization average, the memory minimum, elapsed time, and then evaluate the three expression terms separately in Prometheus. Record the result even when it does not fire. The watcher removes GPU UUIDs from its CSV output; crop UUIDs from screenshots.

Optional negative control: run 50%-duty inference for 12 minutes with the watcher running. Memory remains held while utilization averages about 0.5, so the alert should stay inactive:

```bash
python3 scripts/watch-alerts.py --duration 780 --label stall-control &
watcher_pid=$!
podman run --rm \
  --device nvidia.com/gpu=all \
  --security-opt=label=disable \
  --volume "$PWD/workload:/work:ro,Z" \
  --entrypoint python \
  "${WORKLOAD_IMAGE:-tf-after}" \
  /work/load.py --mode steady --duty 50 --duration 720
wait "$watcher_pid"
```

## 4. Temperature and XID

Do not heat the laptop to force a temperature alert. This card did not expose an XID metric in the Day 1 capture. Temperature and XID are covered by the synthetic `promtool test rules` cases only; do not record or claim a live alert screenshot for them.
