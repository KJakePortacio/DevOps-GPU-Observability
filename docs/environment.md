# Environment

## Host

- Operating system and version: Fedora release 44 (Forty Four)
- Host chassis: laptop
- GPU model: NVIDIA GeForce RTX 3050 6GB Laptop GPU
- GPU driver: 620.85.02
- GPU memory: 6144 MiB
- Container runtime: Podman 5.8.11
- Secure Boot: enabled

### Collection output

Collected on 2026-12-16. GPU, Podman, and chassis values below were provided from the host terminal:

```text
$ cat /etc/fedora-release
Fedora release 44 (Forty Four)

$ nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
name, driver_version, memory.total [MiB]
NVIDIA GeForce RTX 3050 6GB Laptop GPU, 620.85.02, 6144 MiB

$ podman --version
podman version 5.8.11

$ hostnamectl | grep -i chassis
             Chassis: laptop 💻
   Chassis Asset Tag: No Asset Tag

$ mokutil --sb-state
SecureBoot enabled
```

The initial collection shell could not access the GPU driver, Podman runtime directory, or system bus. The values above were subsequently confirmed from the host terminal.

## NVIDIA Container Toolkit

- RPM repository file: `/etc/yum.repos.d/nvidia-container-toolkit.repo` is present.
- Installed package: `nvidia-container-toolkit-1.20.2-1.x86_64`.
- CDI spec: generated at `/etc/cdi/nvidia.yaml`; generator reported spec version `0.7.0`.
- CDI discovery: `nvidia-ctk cdi list` found `nvidia.com/gpu=0`, `nvidia.com/gpu=GPU-cd43cde2-da9e-37d5-b215-32d1e698ea27`, and `nvidia.com/gpu=all`.

Generation emitted `Could not locate` warnings for some X11 and Vulkan files, NVIDIA helper tools, and service sockets. CDI generation completed and GPU devices were listed; retain these warnings when evaluating workloads that depend on those components.

```sh
sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml
nvidia-ctk cdi list
```

Regenerate the CDI specification after each NVIDIA driver update.

## Container GPU test

- Command run: `podman run --rm --device nvidia.com/gpu=all --security-opt=label=disable nvcr.io/nvidia/cuda:12.4.1-base-ubi9 nvidia-smi`
- Result: pass — RTX 3050 6GB visible inside container; driver 620.85.02, CUDA UMD 13.5, 6144 MiB VRAM.
- SELinux: no denials observed (`--security-opt=label=disable` used; required on Fedora with Podman rootless).
- Date: 2026-12-16 (Asia/Manila)

## DCGM exporter

- Image: `nvcr.io/nvidia/k8s/dcgm-exporter:4.8.0-4.10.0-distroless`
- Run command: `podman run -d --rm --name dcgm-exporter --device nvidia.com/gpu=all --cap-add SYS_ADMIN --security-opt=label=disable -p 127.0.0.1:9400:9400 <image>`
- Metrics endpoint: `http://localhost:9400/metrics`
- Note: distroless image — no shell; debug from outside the container with `podman logs dcgm-exporter` and `curl`.
- Baseline evidence: `evidence/raw-metrics/day1-metrics-raw.txt` — 15 `DCGM_FI` data lines, 15 metrics exposed:
  - `DCGM_FI_DEV_BOARD_POWER_WATTS`, `DCGM_FI_DEV_GPU_TEMP_CELSIUS`, `DCGM_FI_DEV_GPU_UTIL_RATIO`
  - `DCGM_FI_DEV_FB_CAPACITY_BYTES`, `DCGM_FI_DEV_FB_FREE_BYTES`, `DCGM_FI_DEV_FB_USED_BYTES`, `DCGM_FI_DEV_FB_RESERVED_BYTES`
  - `DCGM_FI_DEV_MEMORY_UTIL_RATIO`, `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ`, `DCGM_FI_DEV_SM_CLOCK_HERTZ`
  - `DCGM_FI_DEV_ENC_UTIL_RATIO`, `DCGM_FI_DEV_DEC_UTIL_RATIO`
  - `DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL`, `DCGM_FI_DEV_PCIE_REPLAY_TOTAL`, `DCGM_FI_DEV_VGPU_LICENSE_STATUS`
- Date: 2026-12-16 (Asia/Manila)

## Stack

- Repository revision: TBD
- Stack component versions: See [../VERSIONS.md](../VERSIONS.md)
- Configuration notes: TBD

## Collection date

2026-12-16 (Asia/Manila)
