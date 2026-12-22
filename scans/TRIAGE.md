# Trivy finding triage

Reviewed the HIGH and CRITICAL findings in the three JSON reports collected on 2026-12-21 UTC with Trivy 0.69.3. The reports contain 198 HIGH finding instances and no CRITICAL findings. All 198 HIGH finding records include a `FixedVersion`. Finding instances can repeat one CVE across multiple packages and bundled binaries, so the totals are not unique CVE counts. The Trivy output did not report a vulnerability database version.

| Image | HIGH finding instances / unique CVEs | Finding groups | Triage action |
| --- | ---: | --- | --- |
| DCGM Exporter | 26 / 10 | Debian libraries (glibc, OpenSSL, zstd) and Go standard library / `golang.org/x/net` findings across the exporter and helper binaries. | Check for an upstream exporter build containing the listed OS and Go fixes. If none is available, assess a rebuilt image with updated base packages and binaries. Keep the current digest until the candidate is tested. |
| Prometheus | 22 / 9 | Go standard library, `golang.org/x/net`, gRPC, compression, and go-openapi YAML handling. | Check for a Prometheus release with the bundled dependency fixes. Verify compatibility and run the repository validation before updating the tag and digest. |
| Grafana | 150 / 20 | Alpine packages, Go standard library and `golang.org/x/net`, plus bundled data-source plugin binaries and their dependencies. Several findings repeat across plugins. | Check for a Grafana image that refreshes both the base packages and bundled binaries. Review the updated image report and validate dashboards and provisioning before updating the pin. |

**Disposition:** temporarily accept the findings in the current pinned images while checking for compatible vendor releases. The JSON `FixedVersion` values indicate that package-level fixes are known to the scan database; they do not identify a compatible, available upstream image or establish that an upgrade is safe for this stack. No image pin was changed as part of this triage. Revisit these findings when a candidate vendor image is available, test that image with the stack, update its tag and digest, and rerun `scripts/scan.sh` before replacing the baseline.

Source reports: [DCGM Exporter](dcgm-exporter-trivy.json), [Prometheus](prometheus-trivy.json), and [Grafana](grafana-trivy.json). The scan totals are also recorded in [SUMMARY.md](SUMMARY.md).
