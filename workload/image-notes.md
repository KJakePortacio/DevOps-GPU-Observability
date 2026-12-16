# Workload image notes

- Image reference: `nvcr.io/nvidia/cuda:12.4.1-base-ubi9`
- Version or digest: `12.4.1-base-ubi9`
- Source: NVIDIA NGC (`nvcr.io`)
- Purpose: CUDA base image used to validate GPU access via CDI in Podman
- GPU/runtime requirements: CDI spec at `/etc/cdi/nvidia.yaml`; `--device nvidia.com/gpu=all --security-opt=label=disable`
- Notes: `nvidia-smi` confirmed GPU visible inside container (RTX 3050 6GB, driver 620.85.02, CUDA UMD 13.5). No SELinux denials observed.
