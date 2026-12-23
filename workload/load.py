#!/usr/bin/env python3
"""Offline PyTorch inference and allocator phases for the Day 3 GPU run."""

import argparse
import math
import os
import signal
import sys
import time


MODEL_ID = os.getenv(
    "MODEL_ID", "distilbert/distilbert-base-uncased-finetuned-sst-2-english"
)
MODEL_REVISION = os.getenv(
    "MODEL_REVISION", "714eb0fa89d2f80546fda750413ed43d93601a13"
)
GIB = 1024**3
MIB = 1024**2
STATUS_INTERVAL = 10.0
HEAVY_MEMORY_LIMIT = 4 * GIB
STOP_REQUESTED = False


def request_stop(_signum, _frame):
    global STOP_REQUESTED
    STOP_REQUESTED = True


def positive_int(value):
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def positive_finite_float(value):
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive number") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return parsed


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        required=True,
        choices=("hold", "steady", "heavy", "fill", "cachehold", "stall"),
        help="hold the model, run inference, fill VRAM, retain cached VRAM, or copy while stalled",
    )
    parser.add_argument("--duration", type=positive_int, default=120, help="run time in seconds")
    parser.add_argument(
        "--duty", type=float, default=50.0, help="steady-mode compute duty cycle (0 to 100 percent)"
    )
    parser.add_argument(
        "--batch", type=positive_int, default=64, help="inference batch size (default: 64)"
    )
    parser.add_argument(
        "--seq", type=positive_int, default=512, help="heavy-mode padded sequence length (default: 512)"
    )
    parser.add_argument(
        "--gib",
        type=positive_finite_float,
        default=None,
        help="GPU allocation size in GiB (fill default: 4.5; cachehold: 3; stall: 1.5)",
    )
    return parser


def memory_values(torch, device):
    allocated = torch.cuda.memory_allocated(device) / MIB
    reserved = torch.cuda.memory_reserved(device) / MIB
    return allocated, reserved


class StatusReporter:
    def __init__(self, torch, device, mode, started, inference_mode):
        self.torch = torch
        self.device = device
        self.mode = mode
        self.started = started
        self.inference_mode = inference_mode
        self.last_report = started
        self.last_iterations = 0
        self.next_report = started + STATUS_INTERVAL

    def emit(self, iterations, status="running", now=None):
        now = time.monotonic() if now is None else now
        elapsed = max(0.0, now - self.started)
        allocated, reserved = memory_values(self.torch, self.device)
        fields = [f"mode={self.mode}", f"elapsed={elapsed:.1f}s"]
        if self.inference_mode:
            interval = max(now - self.last_report, 1e-9)
            rate = (iterations - self.last_iterations) / interval
            fields.append(f"iterations_per_sec={rate:.3f}")
        fields.extend(
            (
                f"memory_allocated_mib={allocated:.1f}",
                f"memory_reserved_mib={reserved:.1f}",
                f"status={status}",
            )
        )
        print(" ".join(fields), flush=True)
        self.last_report = now
        self.last_iterations = iterations
        self.next_report = now + STATUS_INTERVAL

    def maybe_emit(self, iterations):
        now = time.monotonic()
        if now >= self.next_report:
            self.emit(iterations, now=now)


def sleep_until(deadline, reporter, iterations):
    while not STOP_REQUESTED:
        now = time.monotonic()
        if now >= deadline:
            return
        reporter.maybe_emit(iterations)
        sleep_for = min(deadline - now, reporter.next_report - now, 0.25)
        time.sleep(max(0.01, sleep_for))


def load_model(torch, AutoModelForSequenceClassification, AutoTokenizer):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_ID, revision=MODEL_REVISION
    )
    model.to(device)
    model.eval()
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    return tokenizer, model, device


def make_steady_batch(tokenizer, batch_size, device):
    samples = (
        "I love learning new things.",
        "The service was quick and reliable.",
        "This result was disappointing.",
        "The update contains neutral information.",
    )
    texts = [samples[index % len(samples)] for index in range(batch_size)]
    encoded = tokenizer(texts, padding=True, truncation=True, return_tensors="pt")
    return {key: value.to(device) for key, value in encoded.items()}


def make_heavy_batch(tokenizer, batch_size, sequence_length, device, model):
    maximum = getattr(model.config, "max_position_embeddings", None)
    if maximum is not None and sequence_length > maximum:
        raise ValueError(
            f"--seq {sequence_length} exceeds this model's maximum sequence length ({maximum})"
        )
    text = "The sentiment model processes this padded long sequence for GPU load."
    encoded = tokenizer(
        [text] * batch_size,
        padding="max_length",
        truncation=True,
        max_length=sequence_length,
        return_tensors="pt",
    )
    return {key: value.to(device) for key, value in encoded.items()}


def infer(torch, model, inputs, device):
    with torch.inference_mode():
        model(**inputs).logits
    torch.cuda.synchronize(device)


def allocation_fits(torch, device, requested_bytes, reserve_bytes=GIB // 2):
    free_bytes, _total_bytes = torch.cuda.mem_get_info(device)
    usable_bytes = max(0, free_bytes - reserve_bytes)
    if requested_bytes > usable_bytes:
        print(
            "GPU allocation refused: "
            f"requested={requested_bytes / GIB:.2f} GiB, "
            f"free={free_bytes / GIB:.2f} GiB, "
            f"required_free_reserve={reserve_bytes / GIB:.2f} GiB.",
            file=sys.stderr,
            flush=True,
        )
        return False
    return True


def wait_with_status(reporter, duration):
    deadline = time.monotonic() + duration
    while not STOP_REQUESTED and time.monotonic() < deadline:
        reporter.maybe_emit(0)
        sleep_until(min(deadline, reporter.next_report), reporter, 0)


def run_stall(torch, gib, duration):
    """Hold GPU memory and exercise the copy engine without compute kernels."""
    device = torch.device("cuda")
    requested_bytes = int(gib * GIB)
    if not allocation_fits(torch, device, requested_bytes):
        return 2

    held = torch.empty(requested_bytes, dtype=torch.uint8, device=device)
    host = torch.empty(64 * MIB, dtype=torch.uint8).pin_memory()
    gpu = torch.empty(host.shape, dtype=torch.uint8, device=device)
    torch.cuda.synchronize(device)

    started = time.monotonic()
    last_report = started
    copies = 0
    print(f"mode=stall held_gib={gib:.2f} status=started", flush=True)
    while not STOP_REQUESTED and time.monotonic() - started < duration:
        gpu.copy_(host, non_blocking=True)
        torch.cuda.synchronize(device)
        copies += 1
        now = time.monotonic()
        if now - last_report >= STATUS_INTERVAL:
            rate = copies / (now - last_report)
            elapsed = now - started
            print(
                f"mode=stall elapsed={elapsed:.1f}s copies_per_sec={rate:.1f} "
                f"held_gib={gib:.2f} status=running",
                flush=True,
            )
            last_report = now
            copies = 0

    torch.cuda.synchronize(device)
    print("mode=stall status=stopped" if STOP_REQUESTED else "mode=stall status=complete", flush=True)
    del gpu, host, held
    return 0


def run_inference(torch, model, inputs, device, args, reporter):
    end_time = reporter.started + args.duration
    iterations = 0
    cycle_seconds = 1.0
    compute_seconds = (
        cycle_seconds
        if args.mode == "heavy"
        else cycle_seconds * args.duty / 100.0
    )

    if args.mode == "heavy":
        torch.cuda.reset_peak_memory_stats(device)

    while not STOP_REQUESTED and time.monotonic() < end_time:
        cycle_start = time.monotonic()
        compute_end = min(cycle_start + compute_seconds, end_time)
        while (
            not STOP_REQUESTED
            and time.monotonic() < end_time
            and time.monotonic() < compute_end
        ):
            infer(torch, model, inputs, device)
            iterations += 1
            if args.mode == "heavy":
                peak_bytes = torch.cuda.max_memory_allocated(device)
                if peak_bytes > HEAVY_MEMORY_LIMIT:
                    print(
                        "Heavy-mode memory limit exceeded: "
                        f"peak={peak_bytes / GIB:.2f} GiB, limit=4.00 GiB; stopping cleanly.",
                        file=sys.stderr,
                        flush=True,
                    )
                    return iterations, 2
            reporter.maybe_emit(iterations)

        if args.mode == "steady" and args.duty < 100.0:
            sleep_until(min(cycle_start + cycle_seconds, end_time), reporter, iterations)

    return iterations, 0


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.gib is None:
        args.gib = 1.5 if args.mode == "stall" else (3.0 if args.mode == "cachehold" else 4.5)
    if not 0.0 <= args.duty <= 100.0:
        parser.error("--duty must be between 0 and 100")
    if args.mode in ("fill", "cachehold", "stall") and args.gib <= 0:
        parser.error("--gib must be greater than zero")

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    # The image is built with HF_HUB_OFFLINE=1; enforce it before importing Transformers too.
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        import torch
    except ImportError as exc:
        print(f"PyTorch import failed: {exc}", file=sys.stderr, flush=True)
        return 2

    if args.mode == "stall":
        if not torch.cuda.is_available():
            print("No CUDA-visible GPU found; workload stopped.", file=sys.stderr, flush=True)
            return 2
        try:
            return run_stall(torch, args.gib, args.duration)
        except torch.cuda.OutOfMemoryError as exc:
            print(f"CUDA allocation ran out of memory: {exc}", file=sys.stderr, flush=True)
            return 2

    try:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError as exc:
        print(f"Transformers import failed: {exc}", file=sys.stderr, flush=True)
        return 2

    try:
        tokenizer, model, device = load_model(
            torch, AutoModelForSequenceClassification, AutoTokenizer
        )
    except Exception as exc:
        print(f"Offline model load failed: {exc}", file=sys.stderr, flush=True)
        return 2

    if device.type != "cuda":
        print("No CUDA-visible GPU found; workload stopped.", file=sys.stderr, flush=True)
        return 2

    try:
        if args.mode == "steady":
            inputs = make_steady_batch(tokenizer, args.batch, device)
        elif args.mode == "heavy":
            inputs = make_heavy_batch(tokenizer, args.batch, args.seq, device, model)
        else:
            inputs = None
    except (ValueError, RuntimeError) as exc:
        print(f"Could not prepare the inference batch: {exc}", file=sys.stderr, flush=True)
        return 2

    started = time.monotonic()
    reporter = StatusReporter(
        torch, device, args.mode, started, args.mode in ("steady", "heavy")
    )
    reporter.emit(0, status="started", now=started)
    iterations = 0
    result = 0

    try:
        if args.mode in ("steady", "heavy"):
            iterations, result = run_inference(torch, model, inputs, device, args, reporter)
        elif args.mode == "fill":
            requested_bytes = int(args.gib * GIB)
            if not allocation_fits(torch, device, requested_bytes):
                result = 2
            else:
                retained = torch.empty(requested_bytes, dtype=torch.uint8, device=device)
                torch.cuda.synchronize(device)
                print(f"mode=fill allocated_gib={args.gib:.2f} status=holding", flush=True)
                wait_with_status(reporter, args.duration)
                del retained
        elif args.mode == "cachehold":
            requested_bytes = int(args.gib * GIB)
            if not allocation_fits(torch, device, requested_bytes):
                result = 2
            else:
                cached = torch.empty(requested_bytes, dtype=torch.uint8, device=device)
                torch.cuda.synchronize(device)
                del cached
                # Deliberately do not call torch.cuda.empty_cache(): reserved memory stays cached.
                print(f"mode=cachehold released_gib={args.gib:.2f} status=holding", flush=True)
                wait_with_status(reporter, args.duration)
        else:  # hold
            wait_with_status(reporter, args.duration)
    except torch.cuda.OutOfMemoryError as exc:
        print(f"CUDA allocation or inference ran out of memory: {exc}", file=sys.stderr, flush=True)
        result = 2

    elapsed_status = "stopped" if STOP_REQUESTED else ("aborted" if result else "complete")
    reporter.emit(iterations, status=elapsed_status)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
