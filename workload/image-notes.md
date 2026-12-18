# Workload image notes

- Image reference: `tf-after` (local tag documented by the Task 1 README; override with `WORKLOAD_IMAGE` if the Podman tag differs)
- Source: `/home/kjake/Documents/Code/DevOps/layer-demo/tf-demo/Dockerfile.after`
- Base image: `nvidia/cuda:13.2.0-cudnn-runtime-ubuntu24.04` pinned by digest
- Runtime: PyTorch 2.15.0, Transformers 5.24.1, virtual environment at `/opt/venv`
- Model: `distilbert/distilbert-base-uncased-finetuned-sst-2-english`, revision `714eb0fa89d2f80546fda750413ed43d93601a13`
- Baked cache: `HF_HOME=/opt/huggingface`; `HF_HUB_OFFLINE=1`
- Identity and invocation: UID/GID 1001; `PATH` starts with `/opt/venv/bin`; image entrypoint is `python app.py`. The phase runner overrides it with `--entrypoint python` to run `/work/load.py`.
- GPU/runtime requirements: Podman CDI device `nvidia.com/gpu=all`; `--security-opt=label=disable`. The Task 1 README documents the host `render` group as the fallback when CUDA is not visible.
- Model loading: `app.py` loads the tokenizer and `AutoModelForSequenceClassification` by the model ID and pinned revision, moves the model to CUDA when available, then calls `eval()`.
