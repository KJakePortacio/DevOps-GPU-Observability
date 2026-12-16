# GPU Observability Report

## 1. Objective

Describe the question this observation run is intended to answer.

**Day 1 environment snapshot:** Fedora 44 laptop, kernel `7.3.8-200.fc44.x86_64`, Podman host version previously recorded as `5.8.11`, NVIDIA GeForce RTX 3050 6GB Laptop GPU, driver `620.85.02`, CUDA UMD `13.5`, 6144 MiB, and a 60 W power limit. Secure Boot is enabled. The current collection shell could not access the Podman runtime directory, system bus, or NVIDIA driver; see [docs/environment.md](docs/environment.md) for command output.

## 2. Environment

Full environment detail is in [docs/environment.md](docs/environment.md). Summary below.

**Host**

| Property | Value |
| --- | --- |
| OS | Fedora release 44 (Forty Four) |
| Chassis | Laptop |
| Secure Boot | Enabled |
| Container runtime | Podman 5.8.11 |

**GPU**

| Property | Value |
| --- | --- |
| Model | NVIDIA GeForce RTX 3050 6GB Laptop GPU |
| Driver | 620.85.02 |
| CUDA UMD | 13.5 |
| VRAM | 6144 MiB |
| PCI bus ID | 00000000:01:00.0 |
| UUID | GPU-cd43cde2-da9e-37d5-b215-32d1e698ea27 |

**NVIDIA Container Toolkit**

| Property | Value |
| --- | --- |
| Package | nvidia-container-toolkit-1.20.2-1.x86_64 |
| CDI spec | `/etc/cdi/nvidia.yaml`, version 0.7.0 |
| CDI devices | `nvidia.com/gpu=0`, `nvidia.com/gpu=all` |

CDI generation emitted warnings for missing X11, Vulkan, and MPS paths. These are not required for headless CUDA compute workloads and do not affect metric collection.

**Container GPU access test**

Run on 2026-12-16:

```sh
podman run --rm --device nvidia.com/gpu=all --security-opt=label=disable \
  nvcr.io/nvidia/cuda:12.4.1-base-ubi9 nvidia-smi
```

Result: pass. RTX 3050 6GB visible inside container. No SELinux denials observed.

## 3. Stack Configuration

Record the monitoring components and relevant settings. See [VERSIONS.md](VERSIONS.md).

## 4. Method

Describe the collection procedure and workload phases.

## 5. Baseline

Summarize measurements collected before the workload.

## 6. Workload Results

Summarize observations for each workload phase.

## 7. Alerts and Dashboard Findings

Record alert outcomes and notable dashboard observations.

## 8. Evidence

**Baseline metrics**

- File: [`evidence/raw-metrics/day1-metrics-raw.txt`](evidence/raw-metrics/day1-metrics-raw.txt)
- Captured: 2026-12-16 (Asia/Manila)
- Command: `curl -s localhost:9400/metrics > evidence/raw-metrics/day1-metrics-raw.txt`
- DCGM_FI series count: 15
- GPU confirmed in labels: `modelName="NVIDIA GeForce RTX 3050 6GB Laptop GPU"`, `DCGM_FI_SYSTEM_DRIVER_VERSION="620.85.02"`

**Day 1 follow-up evidence**

- Exporter log capture: [`evidence/day1-exporter.log`](evidence/day1-exporter.log); Podman could not read exporter logs in the collection shell.
- Five-sample power cross-check: [`evidence/day1-power-crosscheck.txt`](evidence/day1-power-crosscheck.txt); the NVIDIA driver and local exporter endpoint were unavailable to the collection shell.
- Metric inventory: [`evidence/day1-metric-inventory.md`](evidence/day1-metric-inventory.md), based only on the raw Day 1 metrics file.

**Issues encountered on day 1**

| symptom | cause | fix | time lost |
| --- | --- | --- | --- |
| `podman compose up -d` failed | `docker-compose` used instead of `podman-compose`; Podman socket inactive | Installed `podman-compose` via `dnf` | |
| Prometheus `permission denied` on config mount | SELinux label `user_home_t` on files under `~/` blocks container reads | Added `:z` relabel option to all bind mounts in `compose.yaml` | |
| Grafana crash-looping (11 restarts) | Dashboard bind mount at `/var/lib/grafana/dashboards` conflicted with `grafana-data` named volume at `/var/lib/grafana` | Moved dashboard mount to `/etc/grafana/dashboards`; updated provisioning path | |
| Grafana login failed after fresh volume init | `GF_SECURITY_ADMIN_USER` not set; Grafana 12 requires both user and password env vars explicitly | Added `GF_SECURITY_ADMIN_USER: admin` to compose environment | |
| Port 3000 `address already in use` | Stale `docker-proxy` processes (PIDs 7141, 7148) left over from earlier failed `docker-compose` run | Killed with `sudo kill 7141 7148` | |
| Prometheus target `dcgm-exporter` health=down | dcgm-exporter bound to `127.0.0.1:9400`; unreachable from Podman bridge network via `host.containers.internal` | Restarted dcgm-exporter with `-p 9400:9400` (binds to `0.0.0.0`) | |

## 9. Conclusion and Limitations

Summarize findings, caveats, and follow-up work.
