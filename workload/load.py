#!/usr/bin/env python3
"""Small TensorFlow GPU phases for the Day 3 observability run."""

import argparse
import signal
import sys
import time


STOP_REQUESTED = False
MAX_MATRIX_SIZE = 8192


def request_stop(_signum, _frame):
    global STOP_REQUESTED
    STOP_REQUESTED = True


def positive_int(value):
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def non_negative_float(value):
    parsed = float(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return parsed


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        required=True,
        choices=("hold", "steady", "heavy", "prealloc"),
        help="hold memory, run duty-cycled or continuous matmul, or show allocator preallocation",
    )
    parser.add_argument("--duration", type=positive_int, default=120, help="run time in seconds")
    parser.add_argument(
        "--size",
        type=positive_int,
        default=8192,
        help=f"square float32 matrix width (maximum {MAX_MATRIX_SIZE})",
    )
    parser.add_argument(
        "--duty",
        type=float,
        default=50.0,
        help="steady mode compute duty cycle from 0 to 100 percent (default: 50)",
    )
    return parser


def wait_until(deadline):
    while not STOP_REQUESTED:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 0.25))


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.size > MAX_MATRIX_SIZE:
        parser.error(f"--size must be at most {MAX_MATRIX_SIZE} to limit GPU memory use")
    if not 0.0 <= args.duty <= 100.0:
        parser.error("--duty must be between 0 and 100")

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    try:
        import tensorflow as tf
    except ImportError as exc:
        print(f"TensorFlow import failed: {exc}", file=sys.stderr, flush=True)
        return 2

    gpus = tf.config.list_physical_devices("GPU")
    if not gpus:
        print("No TensorFlow-visible GPU found; workload stopped.", file=sys.stderr, flush=True)
        return 2

    if args.mode != "prealloc":
        for gpu in gpus:
            try:
                tf.config.experimental.set_memory_growth(gpu, True)
            except RuntimeError as exc:
                print(f"Could not enable TensorFlow memory growth: {exc}", file=sys.stderr, flush=True)
                return 2

    retained = []
    matrix_a = None
    matrix_b = None
    try:
        with tf.device("/GPU:0"):
            if args.mode == "hold":
                retained.append(tf.zeros((args.size, args.size), dtype=tf.float32))
                retained[0][0, 0].numpy()
            elif args.mode in ("steady", "heavy"):
                matrix_a = tf.ones((args.size, args.size), dtype=tf.float32)
                matrix_b = tf.ones((args.size, args.size), dtype=tf.float32)
                matrix_a[0, 0].numpy()
                matrix_b[0, 0].numpy()
            else:
                # The first GPU allocation triggers TensorFlow's default allocator policy.
                retained.append(tf.zeros((1,), dtype=tf.float32))
                retained[0].numpy()
    except Exception as exc:  # TensorFlow exposes several runtime-specific allocation errors.
        print(f"GPU setup failed: {exc}", file=sys.stderr, flush=True)
        return 2

    started = time.monotonic()
    end_time = started + args.duration
    next_status = started + 10.0
    operations = 0
    print(
        f"mode={args.mode} duration={args.duration}s size={args.size} duty={args.duty:g}% "
        "status=running",
        flush=True,
    )

    if args.mode in ("steady", "heavy"):
        cycle_seconds = 1.0
        compute_seconds = 1.0 if args.mode == "heavy" else cycle_seconds * args.duty / 100.0
        while not STOP_REQUESTED and time.monotonic() < end_time:
            cycle_start = time.monotonic()
            compute_end = cycle_start + compute_seconds
            while (
                not STOP_REQUESTED
                and time.monotonic() < end_time
                and time.monotonic() < compute_end
            ):
                with tf.device("/GPU:0"):
                    result = tf.linalg.matmul(matrix_a, matrix_b)
                    result[0, 0].numpy()
                operations += 1
                now = time.monotonic()
                if now >= next_status:
                    print(
                        f"mode={args.mode} elapsed={int(now - started)}s "
                        f"matmuls={operations} status=running",
                        flush=True,
                    )
                    next_status += 10.0
            if args.mode == "steady" and args.duty < 100.0:
                wait_until(min(cycle_start + cycle_seconds, end_time))
    else:
        while not STOP_REQUESTED and time.monotonic() < end_time:
            now = time.monotonic()
            if now >= next_status:
                print(
                    f"mode={args.mode} elapsed={int(now - started)}s status=running",
                    flush=True,
                )
                next_status += 10.0
            wait_until(min(next_status, end_time))

    elapsed = int(time.monotonic() - started)
    exit_reason = "stopped" if STOP_REQUESTED else "complete"
    print(
        f"mode={args.mode} elapsed={elapsed}s matmuls={operations} status={exit_reason}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
