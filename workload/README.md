# Day 3 workload

The workload uses the optimized Task 1 image built from `Dockerfile.after` in `/home/kjake/Documents/Code/DevOps/layer-demo/tf-demo`. Its local image tag is `tf-after`; set `WORKLOAD_IMAGE` if the image has a different tag in Podman.

The image contains PyTorch 2.15.0 and Transformers 5.24.1, runs as UID 1001, and sets `HF_HUB_OFFLINE=1`. It bakes `distilbert/distilbert-base-uncased-finetuned-sst-2-english` revision `714eb0fa89d2f80546fda750413ed43d93601a13` under `HF_HOME=/opt/huggingface`. `Dockerfile.after` puts `/opt/venv/bin` first on `PATH` and defines `ENTRYPOINT ["python", "app.py"]`. The runner overrides that entrypoint with `python` and passes `/work/load.py`, so it uses the image's virtual-environment Python.

`load.py` loads the tokenizer and sequence-classification model with the same IDs, revision, `from_pretrained` calls, device selection, `.to(device)`, and `.eval()` sequence as `app.py`. It forces Hugging Face offline mode before importing Transformers.

## Run phases on the host

Start Prometheus, DCGM Exporter, and the Task 1 image in Podman's local image store, then run from this repository root:

```bash
workload/run-phases.sh
```

The runner checks `http://127.0.0.1:9090/-/ready`, verifies `DCGM_FI_` samples at `http://127.0.0.1:9400/metrics`, and runs `torch.cuda.is_available()` inside the image before starting phases. If CUDA is unavailable, it prints the Task 1 README's `--group-add` hint and exits. It checks exporter temperature at phase start and every 10 seconds; above 85 °C it stops the active container, records the phase as aborted, and exits non-zero. Ctrl-C also stops the active container and records an aborted phase.

Default phases are A idle 120 s (no container), B model loaded without inference 120 s, C steady inference 180 s, D heavy inference 180 s, and E stopped 60 s (no container). Optional phase F runs for 60 s when `RUN_CACHEHOLD=1`. Every duration is configurable with `PHASE_A_SECONDS` through `PHASE_F_SECONDS`.

The inference defaults are a steady batch of 8 at 50% duty and a heavy batch of 64 padded to 512 tokens. Set `STEADY_BATCH`, `STEADY_DUTY`, `HEAVY_BATCH`, or `HEAVY_SEQ` to adjust them. Heavy mode runs continuously and stops if PyTorch's peak allocated GPU memory exceeds 4 GiB. `load.py --mode fill` defaults to 4.5 GiB and refuses allocations that would leave less than 0.5 GiB free. Cachehold defaults to 3 GiB and releases its tensor without calling `torch.cuda.empty_cache()`.

`load.py --mode stall` skips model loading, holds 1.5 GiB by default, and repeatedly copies a pinned 64 MiB host buffer to the GPU. It uses the copy path without inference kernels so the operator can measure whether `DCGM_FI_DEV_GPU_UTIL_RATIO` stays near zero on this card. It uses the same 0.5 GiB free-memory guard as the allocation mode.

The run writes epoch boundaries to `evidence/day3-phases.csv` and date, power profile, AC state, exporter collect interval from `podman inspect`, image name, and image digest or ID to `evidence/day3-environment.txt`. The 2026-12-18 A–E run and its Prometheus analysis are recorded in `evidence/day3-phase-summary.md` and `.json`. To refresh the summary after another run, execute `python3 workload/analyze.py` on the GPU host while Prometheus retains the recorded windows.
