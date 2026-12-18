#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

PHASE_CSV="$REPO_ROOT/evidence/day3-phases.csv"
ENVIRONMENT_FILE="$REPO_ROOT/evidence/day3-environment.txt"
READY_URL="http://127.0.0.1:9090/-/ready"
EXPORTER_METRICS_URL="http://127.0.0.1:9400/metrics"
TEMPERATURE_LIMIT=85
WORKLOAD_IMAGE="${WORKLOAD_IMAGE:-tf-after}"

PHASE_A_SECONDS="${PHASE_A_SECONDS:-120}"
PHASE_B_SECONDS="${PHASE_B_SECONDS:-120}"
PHASE_C_SECONDS="${PHASE_C_SECONDS:-180}"
PHASE_D_SECONDS="${PHASE_D_SECONDS:-180}"
PHASE_E_SECONDS="${PHASE_E_SECONDS:-60}"
PHASE_F_SECONDS="${PHASE_F_SECONDS:-60}"
STEADY_BATCH="${STEADY_BATCH:-8}"
STEADY_DUTY="${STEADY_DUTY:-50}"
HEAVY_BATCH="${HEAVY_BATCH:-64}"
HEAVY_SEQ="${HEAVY_SEQ:-512}"
CACHEHOLD_GIB="${CACHEHOLD_GIB:-3}"
RUN_CACHEHOLD="${RUN_CACHEHOLD:-0}"

ACTIVE_PHASE=""
ACTIVE_DESCRIPTION=""
ACTIVE_START=""
CONTAINER_NAME=""
RUN_PID=""

die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

validate_positive_int() {
  local name="$1" value="$2"
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || die "$name must be a positive integer; received '$value'"
}

csv_append() {
  local phase="$1" start="$2" end="$3" description="$4"
  local escaped="${description//\"/\"\"}"
  printf '%s,%s,%s,"%s"\n' "$phase" "$start" "$end" "$escaped" >> "$PHASE_CSV"
}

stop_workload() {
  local result=0
  if [[ -n "$CONTAINER_NAME" ]]; then
    if ! podman stop --time 10 "$CONTAINER_NAME" >/dev/null 2>&1; then
      podman kill "$CONTAINER_NAME" >/dev/null 2>&1 || true
    fi
    CONTAINER_NAME=""
  fi
  if [[ -n "$RUN_PID" ]]; then
    wait "$RUN_PID" 2>/dev/null || result=$?
    RUN_PID=""
  fi
  return "$result"
}

record_aborted_phase() {
  local reason="$1"
  local end_epoch
  end_epoch="$(date +%s)"
  if [[ -n "$ACTIVE_PHASE" ]]; then
    csv_append "$ACTIVE_PHASE" "$ACTIVE_START" "$end_epoch" \
      "$ACTIVE_DESCRIPTION ABORTED: $reason"
    ACTIVE_PHASE=""
  fi
}

on_signal() {
  local signal_name="$1"
  trap - INT TERM
  stop_workload || true
  record_aborted_phase "interrupted by $signal_name"
  printf '\nRun interrupted; workload stopped and the active phase was marked aborted.\n' >&2
  exit 130
}

on_exit() {
  local exit_status=$?
  stop_workload || true
  if [[ -n "$ACTIVE_PHASE" && "$exit_status" -ne 0 ]]; then
    record_aborted_phase "runner exited with status $exit_status"
  fi
}

trap 'on_signal INT' INT
trap 'on_signal TERM' TERM
trap on_exit EXIT

check_services() {
  python3 - "$READY_URL" "$EXPORTER_METRICS_URL" <<'PY'
import sys
import urllib.request

ready_url, metrics_url = sys.argv[1:]
try:
    with urllib.request.urlopen(ready_url, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError(f"Prometheus readiness endpoint returned HTTP {response.status}")
except Exception as exc:
    print(f"Prometheus is not ready at {ready_url}: {exc}", file=sys.stderr)
    raise SystemExit(1)

try:
    with urllib.request.urlopen(metrics_url, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError(f"Exporter metrics endpoint returned HTTP {response.status}")
        text = response.read().decode("utf-8", errors="replace")
except Exception as exc:
    print(f"Exporter metrics are unavailable at {metrics_url}: {exc}", file=sys.stderr)
    raise SystemExit(1)

if not any(line.startswith("DCGM_FI_") for line in text.splitlines()):
    print(f"No DCGM_FI metric samples found at {metrics_url}.", file=sys.stderr)
    raise SystemExit(1)
PY
}

check_cuda_visibility() {
  local output last_line
  if ! output="$(podman run --rm \
    --device nvidia.com/gpu=all \
    --security-opt=label=disable \
    --entrypoint python \
    "$WORKLOAD_IMAGE" \
    -c 'import torch; print(torch.cuda.is_available())' 2>&1)"; then
    printf '%s\n' "$output" >&2
    printf 'GPU is not visible; add --group-add "$(getent group render | cut -d: -f2)" to the podman run command, then retry.\n' >&2
    return 1
  fi
  last_line="$(printf '%s\n' "$output" | tail -n 1 | tr -d '\r')"
  if [[ "$last_line" != "True" ]]; then
    printf '%s\n' "$output" >&2
    printf 'GPU is not visible; add --group-add "$(getent group render | cut -d: -f2)" to the podman run command, then retry.\n' >&2
    return 1
  fi
  printf 'PyTorch CUDA visibility: %s\n' "$last_line"
}

read_temperature() {
  python3 - "$EXPORTER_METRICS_URL" <<'PY'
import math
import sys
import urllib.request

url = sys.argv[1]
try:
    with urllib.request.urlopen(url, timeout=5) as response:
        body = response.read().decode("utf-8", errors="replace")
except Exception as exc:
    print(f"Could not read GPU temperature from the exporter: {exc}", file=sys.stderr)
    raise SystemExit(1)

values = []
for line in body.splitlines():
    if line.startswith("DCGM_FI_DEV_GPU_TEMP_CELSIUS") and not line.startswith("#"):
        parts = line.rsplit(None, 1)
        if len(parts) == 2:
            try:
                value = float(parts[1])
            except ValueError:
                continue
            if math.isfinite(value):
                values.append(value)

if not values:
    print("GPU temperature metric is missing or has no numeric sample.", file=sys.stderr)
    raise SystemExit(1)
print(max(values))
PY
}

check_temperature_or_abort() {
  local temperature
  if ! temperature="$(read_temperature)"; then
    stop_workload || true
    record_aborted_phase "temperature read failed"
    die "GPU temperature could not be read; workload stopped for safety."
  fi
  if python3 - "$temperature" "$TEMPERATURE_LIMIT" <<'PY'
import sys
raise SystemExit(0 if float(sys.argv[1]) > float(sys.argv[2]) else 1)
PY
  then
    stop_workload || true
    record_aborted_phase "GPU temperature ${temperature}C exceeded ${TEMPERATURE_LIMIT}C"
    die "GPU temperature ${temperature}C exceeded ${TEMPERATURE_LIMIT}C; workload stopped."
  fi
  printf 'GPU temperature check: %s C (limit %s C)\n' "$temperature" "$TEMPERATURE_LIMIT"
}

record_environment() {
  local recorded_at power_profile ac_state inspect_env exporter_interval
  local image_json image_digest
  recorded_at="$(date --iso-8601=seconds)"
  if command -v powerprofilesctl >/dev/null 2>&1; then
    power_profile="$(powerprofilesctl get 2>&1 || printf 'unavailable (powerprofilesctl get failed)')"
  else
    power_profile="unavailable (powerprofilesctl not installed)"
  fi

  ac_state=""
  shopt -s nullglob
  for supply in /sys/class/power_supply/*; do
    [[ -r "$supply/type" && -r "$supply/online" ]] || continue
    supply_type="$(<"$supply/type")"
    [[ "$supply_type" == "Mains" || "$supply_type" == "USB" ]] || continue
    ac_state+="$(basename "$supply") type=$supply_type online=$(<"$supply/online"); "
  done
  shopt -u nullglob
  [[ -n "$ac_state" ]] || ac_state="no AC adapter online-state file found"

  inspect_env="$(podman inspect --format '{{json .Config.Env}}' dcgm-exporter 2>/dev/null)" || \
    die "Could not inspect the dcgm-exporter container; start the stack with container name dcgm-exporter."
  exporter_interval="$(python3 -c 'import json,sys; e=json.loads(sys.stdin.read() or "[]"); v=[x for x in e if x.startswith(("DCGM_EXPORTER_COLLECT_INTERVAL=", "DCGM_EXPORTER_INTERVAL="))]; print("; ".join(v) if v else "not set in container environment")' <<< "$inspect_env")"

  image_json="$(podman image inspect "$WORKLOAD_IMAGE" 2>/dev/null)" || \
    die "WORKLOAD_IMAGE '$WORKLOAD_IMAGE' is not available locally; build or pull it before the run."
  image_digest="$(python3 -c 'import json,sys; x=json.loads(sys.stdin.read()); x=x[0] if isinstance(x,list) else x; d=x.get("Digest") or ""; repos=x.get("RepoDigests") or []; d=d or (repos[0].rsplit("@",1)[-1] if repos else ""); d=d or x.get("Id") or "unavailable"; print(d)' <<< "$image_json")"

  {
    printf '\n## Run recorded %s\n' "$recorded_at"
    printf 'Date: %s\n' "$recorded_at"
    printf 'Power profile: %s\n' "$power_profile"
    printf 'AC adapter online state from /sys/class/power_supply: %s\n' "$ac_state"
    printf 'Exporter collect-interval environment: %s (from podman inspect)\n' "$exporter_interval"
    printf 'Workload image: %s\n' "$WORKLOAD_IMAGE"
    printf 'Workload image digest or local image ID: %s\n' "$image_digest"
    printf 'GPU UUIDs: not recorded\n'
  } >> "$ENVIRONMENT_FILE"
}

run_phase() {
  local phase="$1" description="$2" duration="$3" mode="${4:-}"
  if (( $# >= 4 )); then
    shift 4
  else
    shift "$#"
  fi
  local deadline interval wait_status end_epoch phase_started_mono
  local -a mode_args=("$@")
  ACTIVE_PHASE="$phase"
  ACTIVE_DESCRIPTION="$description"
  ACTIVE_START="$(date +%s)"
  phase_started_mono="$SECONDS"

  check_temperature_or_abort

  if [[ -n "$mode" ]]; then
    CONTAINER_NAME="day3-workload-${phase,,}-$$"
    printf 'Starting phase %s (%s), duration %ss, mode=%s.\n' "$phase" "$description" "$duration" "$mode"
    podman run --rm --name "$CONTAINER_NAME" \
      --device nvidia.com/gpu=all \
      --security-opt=label=disable \
      -v "$PWD/workload:/work:ro,Z" \
      --entrypoint python \
      "$WORKLOAD_IMAGE" /work/load.py \
      --mode "$mode" --duration "$duration" "${mode_args[@]}" &
    RUN_PID=$!
  else
    printf 'Starting phase %s (%s), duration %ss, no workload container.\n' "$phase" "$description" "$duration"
  fi

  deadline=$((phase_started_mono + duration))
  while (( SECONDS < deadline )); do
    interval=$((deadline - SECONDS))
    (( interval > 10 )) && interval=10
    sleep "$interval"
    check_temperature_or_abort
  done

  if [[ -n "$RUN_PID" ]]; then
    stop_workload || wait_status=$?
    if [[ "${wait_status:-0}" -ne 0 ]]; then
      end_epoch="$(date +%s)"
      csv_append "$phase" "$ACTIVE_START" "$end_epoch" \
        "$description ABORTED: workload exited with status ${wait_status}"
      ACTIVE_PHASE=""
      die "Workload phase $phase exited with status ${wait_status}."
    fi
  fi

  end_epoch="$(date +%s)"
  csv_append "$phase" "$ACTIVE_START" "$end_epoch" "$description"
  ACTIVE_PHASE=""
  printf 'Finished phase %s at epoch %s.\n' "$phase" "$end_epoch"
}

printf '%s\n' 'Reminder: keep the laptop on AC power and do not change the power profile during the run.'
command -v podman >/dev/null 2>&1 || die "podman is not installed or not on PATH."
command -v python3 >/dev/null 2>&1 || die "python3 is required for host-side HTTP and evidence helpers."

for setting in \
  "PHASE_A_SECONDS:$PHASE_A_SECONDS" "PHASE_B_SECONDS:$PHASE_B_SECONDS" \
  "PHASE_C_SECONDS:$PHASE_C_SECONDS" "PHASE_D_SECONDS:$PHASE_D_SECONDS" \
  "PHASE_E_SECONDS:$PHASE_E_SECONDS" "PHASE_F_SECONDS:$PHASE_F_SECONDS"; do
  validate_positive_int "${setting%%:*}" "${setting#*:}"
done
validate_positive_int STEADY_BATCH "$STEADY_BATCH"
validate_positive_int HEAVY_BATCH "$HEAVY_BATCH"
validate_positive_int HEAVY_SEQ "$HEAVY_SEQ"
python3 - "$STEADY_DUTY" <<'PY' || die "STEADY_DUTY must be a number between 0 and 100."
import math
import sys
try:
    value = float(sys.argv[1])
except ValueError:
    raise SystemExit(1)
raise SystemExit(0 if math.isfinite(value) and 0 <= value <= 100 else 1)
PY
python3 - "$CACHEHOLD_GIB" <<'PY' || die "CACHEHOLD_GIB must be a positive finite number."
import math
import sys
try:
    value = float(sys.argv[1])
except ValueError:
    raise SystemExit(1)
raise SystemExit(0 if math.isfinite(value) and value > 0 else 1)
PY
[[ "$RUN_CACHEHOLD" == "0" || "$RUN_CACHEHOLD" == "1" ]] || die "RUN_CACHEHOLD must be 0 or 1."

check_services || die "Preflight failed; start Prometheus and DCGM Exporter, then retry."
podman image exists "$WORKLOAD_IMAGE" || die "WORKLOAD_IMAGE '$WORKLOAD_IMAGE' is not available in Podman's local image store."
check_cuda_visibility || die "CUDA is unavailable in the workload image; no phases were started."

if [[ ! -e "$PHASE_CSV" || ! -s "$PHASE_CSV" ]]; then
  printf 'phase,start_epoch,end_epoch,description\n' > "$PHASE_CSV"
elif [[ "$(head -n 1 "$PHASE_CSV")" != "phase,start_epoch,end_epoch,description" ]]; then
  die "$PHASE_CSV has an unexpected header; preserve it and correct the header before retrying."
fi
record_environment

run_phase A "idle (no container)" "$PHASE_A_SECONDS"
run_phase B "model loaded, no inference" "$PHASE_B_SECONDS" hold
run_phase C "steady inference (${STEADY_DUTY}% duty)" "$PHASE_C_SECONDS" steady \
  --batch "$STEADY_BATCH" --duty "$STEADY_DUTY"
run_phase D "heavy inference (batch=${HEAVY_BATCH}, seq=${HEAVY_SEQ})" "$PHASE_D_SECONDS" heavy \
  --batch "$HEAVY_BATCH" --seq "$HEAVY_SEQ"
run_phase E "stopped (no container)" "$PHASE_E_SECONDS"
if [[ "$RUN_CACHEHOLD" == "1" ]]; then
  run_phase F "PyTorch cachehold (${CACHEHOLD_GIB} GiB reserved while idle)" "$PHASE_F_SECONDS" cachehold \
    --gib "$CACHEHOLD_GIB"
fi

printf 'Phase run complete. Timestamps: %s\nEnvironment: %s\n' "$PHASE_CSV" "$ENVIRONMENT_FILE"
