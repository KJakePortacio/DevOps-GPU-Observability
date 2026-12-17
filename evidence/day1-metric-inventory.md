NOTE: GPU UUID values are redacted in this evidence file where present.

# 2026-12-16 metric inventory

Source: `evidence/raw-metrics/day1-metrics-raw.txt` only. Each description reproduces that file's `# HELP` text.

| Metric family | Type | `# HELP` text |
| --- | --- | --- |
| `DCGM_FI_DEV_BOARD_POWER_WATTS` | gauge | Power draw (in W). |
| `DCGM_FI_DEV_DEC_UTIL_RATIO` | gauge | Decoder utilization as a ratio. |
| `DCGM_FI_DEV_ENC_UTIL_RATIO` | gauge | Encoder utilization as a ratio. |
| `DCGM_FI_DEV_FB_CAPACITY_BYTES` | gauge | Total framebuffer capacity in bytes. |
| `DCGM_FI_DEV_FB_FREE_BYTES` | gauge | Free framebuffer memory in bytes. |
| `DCGM_FI_DEV_FB_RESERVED_BYTES` | gauge | Reserved framebuffer memory in bytes. |
| `DCGM_FI_DEV_FB_USED_BYTES` | gauge | Used framebuffer memory in bytes. |
| `DCGM_FI_DEV_GPU_ENERGY_JOULES_TOTAL` | counter | GPU energy consumed since the driver was reloaded in joules. |
| `DCGM_FI_DEV_GPU_TEMP_CELSIUS` | gauge | GPU temperature (in C). |
| `DCGM_FI_DEV_GPU_UTIL_RATIO` | gauge | GPU utilization as a ratio. |
| `DCGM_FI_DEV_MEMORY_CLOCK_HERTZ` | gauge | Memory clock frequency in hertz. |
| `DCGM_FI_DEV_MEMORY_UTIL_RATIO` | gauge | Memory utilization as a ratio. |
| `DCGM_FI_DEV_PCIE_REPLAY_TOTAL` | counter | Total number of PCIe retries. |
| `DCGM_FI_DEV_SM_CLOCK_HERTZ` | gauge | SM clock frequency in hertz. |
| `DCGM_FI_DEV_VGPU_LICENSE_STATUS` | gauge | vGPU License status |

## Not seen on this card

Based on the 2026-12-16 raw metrics file and exporter startup log, the following were not exposed:

- `DCGM_FI_PROF_*` fields — DCP profiling not supported on GeForce/laptop GPUs
- XID errors
- Throttle reasons
- ECC fields or values
