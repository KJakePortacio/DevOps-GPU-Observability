# Component versions

Record the pinned versions used by this stack here.

| Component | Version | Notes |
| --- | --- | --- |
| Prometheus | `v3.4.1` | |
| Grafana | `12.0.2` | |
| GPU metrics exporter | `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless` | DCGM 4.8.0, distroless; baseline file records 15 metrics on `:9400/metrics`. Requested Day 1 reference; running image could not be confirmed in this collection. |
| NVIDIA Container Toolkit | 1.20.2 (RPM 1.20.2-1) | Detected on host; not pinned by this stack. |
| Workload image | `nvcr.io/nvidia/cuda:12.4.1-base-ubi9` | CUDA 12.4.1, UBI 9 base; used for CDI GPU access test |

## Day 1 exporter inspection

- Collection date: 2026-12-16 (Asia/Manila).
- Requested image name and tag: `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless` (start attempt failed before image pull; actual running image is unconfirmed).
- `podman inspect dcgm-exporter --format '{{.ImageName}}'`: unavailable; Podman could not access its runtime directory because `/run/user/1000/libpod` is read-only.
- `podman image inspect nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless --format '{{index .RepoDigests 0}}'`: unavailable for the same reason; digest not collected.
- Prometheus and Grafana runtime pins: TBD for Day 2. The versions above remain the existing recorded configuration pins.
