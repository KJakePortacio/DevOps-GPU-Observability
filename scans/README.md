# Baseline scan outputs

Trivy 0.69.3 scan results for the pinned Compose images are in the JSON files in this directory. `SUMMARY.md` records the scanned references, scan date, and HIGH / CRITICAL finding counts. The vulnerability database version was not reported by Trivy.

The reports contain 26 HIGH findings for DCGM Exporter, 22 for Prometheus, and 150 for Grafana, with zero CRITICAL findings. These are finding instances, not unique CVEs: the same CVE can appear against multiple packages or bundled binaries. Every HIGH finding in these reports has a `FixedVersion` value. See [TRIAGE.md](TRIAGE.md) for the grouped review and next steps.

The image pins have not been changed. A listed fixed package version does not establish which upstream image tag is compatible with this stack; select a rebuilt image, verify its provenance and digest, then rerun the scan and stack checks before changing a pin.
