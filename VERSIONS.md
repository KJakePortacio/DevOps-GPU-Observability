# Component versions

Record the pinned versions used by this stack here.

| Component | Version | Notes |
| --- | --- | --- |
| Prometheus | `v3.4.1` | |
| Grafana | `12.0.2` | |
| GPU metrics exporter | `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless` | DCGM 4.8.0, distroless; exposes 15 metrics on `:9400/metrics` |
| NVIDIA Container Toolkit | 1.20.2 (RPM 1.20.2-1) | Detected on host; not pinned by this stack. |
| Workload image | `nvcr.io/nvidia/cuda:12.4.1-base-ubi9` | CUDA 12.4.1, UBI 9 base; used for CDI GPU access test |
