# Day 3 collector fields vs Day 1 exposed metrics

Generated: 2026-12-22T00:30:13+00:00
Source: NVIDIA/dcgm-exporter `etc/` at tag `4.10.0` via the GitHub Contents API.
Default collector saved as `evidence/day3-default-counters-4.10.0.csv`.
Day 1 metric families come only from `evidence/raw-metrics/day1-metrics-raw.txt`.

The comparison uses exact names first, then literal prefix relationships. Prefix-only pairs are marked uncertain; no suffix equivalence is inferred.

## Files listed under `etc/`

- `etc/1.x-compatibility-metrics.csv`
- `etc/AGENTS.md`
- `etc/README.md`
- `etc/config.yaml`
- `etc/dcp-metrics-included.csv`
- `etc/default-counters.csv`

## Configured fields and Day 1 families (27 active rows)

| Configured field | Type | Exact Day 1 family |
| --- | --- | --- |
| `DCGM_FI_DEV_SM_CLOCK_HERTZ` | gauge | `DCGM_FI_DEV_SM_CLOCK_HERTZ` |
| `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ` | gauge | `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ` |
| `DCGM_FI_DEV_MEMORY_TEMP_CELSIUS` | gauge | — |
| `DCGM_FI_DEV_GPU_TEMP_CELSIUS` | gauge | `DCGM_FI_DEV_GPU_TEMP_CELSIUS` |
| `DCGM_FI_DEV_BOARD_POWER_WATTS` | gauge | `DCGM_FI_DEV_BOARD_POWER_WATTS` |
| `DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL` | counter | `DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL` |
| `DCGM_FI_DEV_PCIE_REPLAY_TOTAL` | counter | `DCGM_FI_DEV_PCIE_REPLAY_TOTAL` |
| `DCGM_FI_DEV_GPU_UTIL_RATIO` | gauge | `DCGM_FI_DEV_GPU_UTIL_RATIO` |
| `DCGM_FI_DEV_MEMORY_UTIL_RATIO` | gauge | `DCGM_FI_DEV_MEMORY_UTIL_RATIO` |
| `DCGM_FI_DEV_ENC_UTIL_RATIO` | gauge | `DCGM_FI_DEV_ENC_UTIL_RATIO` |
| `DCGM_FI_DEV_DEC_UTIL_RATIO` | gauge | `DCGM_FI_DEV_DEC_UTIL_RATIO` |
| `DCGM_FI_DEV_XID_ERROR` | gauge | — |
| `DCGM_FI_DEV_FB_CAPACITY_BYTES` | gauge | `DCGM_FI_DEV_FB_CAPACITY_BYTES` |
| `DCGM_FI_DEV_FB_FREE_BYTES` | gauge | `DCGM_FI_DEV_FB_FREE_BYTES` |
| `DCGM_FI_DEV_FB_USED_BYTES` | gauge | `DCGM_FI_DEV_FB_USED_BYTES` |
| `DCGM_FI_DEV_FB_RESERVED_BYTES` | gauge | `DCGM_FI_DEV_FB_RESERVED_BYTES` |
| `DCGM_FI_DEV_NVLINK_THROUGHPUT_BYTES_PER_SECOND` | gauge | — |
| `DCGM_FI_DEV_VGPU_LICENSE_STATUS` | gauge | `DCGM_FI_DEV_VGPU_LICENSE_STATUS` |
| `DCGM_FI_DEV_ROW_REMAP_UNCORRECTABLE_TOTAL` | counter | — |
| `DCGM_FI_DEV_ROW_REMAP_CORRECTABLE_TOTAL` | counter | — |
| `DCGM_FI_DEV_ROW_REMAP_FAILED` | gauge | — |
| `DCGM_FI_SYSTEM_DRIVER_VERSION` | label (label row; attaches a label rather than a family) | — |
| `DCGM_FI_PROF_GR_ENGINE_UTIL_RATIO` | gauge | — |
| `DCGM_FI_PROF_TENSOR_UTIL_RATIO` | gauge | — |
| `DCGM_FI_PROF_DRAM_UTIL_RATIO` | gauge | — |
| `DCGM_FI_PROF_PCIE_TX_BYTES_PER_SECOND` | gauge | — |
| `DCGM_FI_PROF_PCIE_RX_BYTES_PER_SECOND` | gauge | — |

## Uncertain prefix matches

None.

## Configured fields with no prefix match

- `DCGM_FI_DEV_MEMORY_TEMP_CELSIUS`
- `DCGM_FI_DEV_XID_ERROR`
- `DCGM_FI_DEV_NVLINK_THROUGHPUT_BYTES_PER_SECOND`
- `DCGM_FI_DEV_ROW_REMAP_UNCORRECTABLE_TOTAL`
- `DCGM_FI_DEV_ROW_REMAP_CORRECTABLE_TOTAL`
- `DCGM_FI_DEV_ROW_REMAP_FAILED`
- `DCGM_FI_PROF_GR_ENGINE_UTIL_RATIO`
- `DCGM_FI_PROF_TENSOR_UTIL_RATIO`
- `DCGM_FI_PROF_DRAM_UTIL_RATIO`
- `DCGM_FI_PROF_PCIE_TX_BYTES_PER_SECOND`
- `DCGM_FI_PROF_PCIE_RX_BYTES_PER_SECOND`

## Day 1 families not matched by a configured field

None.

A configured row without a Day 1 family is not proof that the field is unsupported; the runtime GPU, driver, exporter configuration, and Day 1 capture can differ.

No GPU UUID labels are included.
