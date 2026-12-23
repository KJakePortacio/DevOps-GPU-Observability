# Trivy finding triage

The package-level triage below is based on the baseline reports collected on 2026-12-21 UTC with Trivy 0.69.3. Those reports contain 198 HIGH finding instances, no CRITICAL findings, and 10, 9, and 20 unique HIGH CVEs in DCGM Exporter, Prometheus, and Grafana respectively (24 distinct CVE IDs across all three images). Every finding instance has a `FixedVersion`. Repeated CVEs in separate packages or binaries account for the difference between instances and unique CVEs. The scan covered HIGH and CRITICAL only; MEDIUM findings, including any in reachable paths, are not triaged. Trivy did not report its vulnerability database version.

## Stack exposure used for this triage

Compose publishes the Prometheus, Grafana, and exporter ports on host loopback, and all three services share the compose network. Loopback binding reduces exposure but is not treated as proof of inaccessibility. Grafana anonymous access is disabled and its only provisioned datasource is Prometheus over HTTP. Prometheus has no remote-write, remote-read, xDS, or gRPC listener configured. No attacker-controlled external traffic path was verified. `maybe` means the package is in a running service, but the vulnerable call path or required attacker input has not been established from this deployment. `no` records a concrete absent feature or inactive tool path. No finding is marked `yes` on the evidence available.

## DCGM Exporter

| Package | CVE(s) | Installed | Fixed in | Exploitable in our stack | Reason | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `stdlib` | CVE-2026-97044, CVE-2026-97047, CVE-2026-97048, CVE-2026-97049, CVE-2026-97050, CVE-2026-97053 | Go 1.27.4 | 1.27.5 (1.26.12 where listed) | maybe | The exporter HTTP service runs, but the scan does not establish that its request path reaches the affected standard-library functions. | Upgrade to a vendor exporter image; verify metric names and rerun the smoke checks. |
| `golang.org/x/net` | CVE-2026-97044, CVE-2026-97047 | v0.63.0 | v0.64.0 | maybe | The package is in the running binary; affected IDNA or HTTP/2 paths are not established for the exporter listener. | Check for a fixed vendor image and validate its metrics. |
| `libc6` | CVE-2026-136270 | 2.41-12+deb13u5 | 2.41-12+deb13u6 | maybe | A base runtime library is present; the affected operation and input path are not identified by the image scan. | Prefer a vendor image with the fixed base package. |
| `libssl3t64`, `openssl-provider-fips` | CVE-2026-107494, CVE-2026-124709 | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | no | The exporter is a Go service exposing plain HTTP on port 9400; this stack does not configure an OpenSSL/FIPS TLS path. | Update through the vendor image when available; do not patch the pinned image in place. |
| `libzstd1` | CVE-2026-124851 | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 | no | The exporter serves metrics and does not accept compressed Zstandard input in this stack. | Update through the vendor image when available. |

## Prometheus

| Package | CVE(s) | Installed | Fixed in | Exploitable in our stack | Reason | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `stdlib` | CVE-2026-97044, CVE-2026-97047, CVE-2026-97048, CVE-2026-97049, CVE-2026-97053 | Go 1.26.10 | 1.26.12 (or 1.27.5 where listed) | maybe | Prometheus' HTTP API and web UI run; whether requests can reach each affected handler is unverified. | Upgrade to a compatible Prometheus patch and run rule, dashboard, target, and API smoke checks. |
| `golang.org/x/net` | CVE-2026-78661, CVE-2026-97044, CVE-2026-97047 | v0.60.0 | v0.62.0 for CVE-2026-78661; v0.64.0 for CVE-2026-97044/97047 | maybe | The module is bundled, but the scan does not show which vulnerable HTML or HTTP/2 functions are called by configured endpoints. | Upgrade Prometheus to a compatible fixed build and validate its API and targets. |
| `github.com/go-openapi/swag/yamlutils` | CVE-2026-85280 | v0.26.0 | v0.27.1 | maybe | The dependency is bundled; this stack has no user-supplied YAML endpoint, but the exact in-process call path is not proven absent. | Upgrade to a vendor build with the fixed dependency. |
| `github.com/klauspost/compress` | CVE-2026-116591 | v1.18.7 | v1.20.2 | maybe | The issue affects applications decompressing untrusted Zstandard frames; configured Prometheus endpoints do not establish whether that decoder is reachable. | Upgrade to a compatible fixed build; validate scrape and query behavior. |
| `google.golang.org/grpc` | CVE-2026-84445 | v1.83.1 | v1.83.2 | no | The advisory requires an xDS gRPC server; compose configures no xDS or gRPC listener. | Upgrade with the next compatible Prometheus image. |

## Grafana family triage

The 150 instances collapse into five runtime or image families. Go `stdlib`, `golang.org/x/net`, and `klauspost/compress` are in the Grafana server binary, so their CVEs are listed individually in the appendix. Grafana provisions only the Prometheus datasource; Tempo and OpenFGA features are not provisioned. The BusyBox and `ssl_client` findings concern image utilities rather than a service endpoint.

| Family / package | CVEs | Exploitable in our stack | Reason | Action |
| --- | --- | --- | --- | --- |
| Go standard library (`stdlib`) | 10; see appendix | maybe | Grafana's authenticated web/API server runs, but the scan does not prove that each vulnerable parser or transport path is reachable with this configuration. | Upgrade to a fixed Grafana image; smoke-test login, datasource, dashboard, and API. |
| `golang.org/x/net` | 4; see appendix | maybe | Bundled network helpers are present in the running binary; exact affected paths and attacker-controlled inputs are unverified. | Upgrade to a fixed Grafana image and validate the provisioned datasource. |
| `github.com/klauspost/compress` | CVE-2026-116591 | maybe | The server dependency is bundled; this CVE is exploitable only when vulnerable Zstandard decoding receives crafted input, and that path is not established here. | Upgrade to a fixed Grafana image. |
| `github.com/grafana/tempo`, `github.com/openfga/openfga` | CVE-2026-21728, CVE-2026-28377, CVE-2026-137181 | maybe | These dependencies are compiled or bundled with Grafana; no Tempo datasource is provisioned, and OpenFGA/Zanzana is not configured, but feature gating and call paths are not proven absent. | Upgrade to a Grafana build with corrected dependencies; keep unused features disabled. |
| Alpine `busybox`, `busybox-binsh`, `ssl_client`, `libcrypto3`, `libssl3` | 9; see appendix | no | These findings concern command-line utilities or OpenSSL libraries. The running service uses its Go server and the stack provisions only plain HTTP to Prometheus; the affected utility/TLS paths are not part of the configured service flow. | Pick a vendor Grafana image with fixed Alpine packages and rerun the image scan. |

### Grafana CVE appendix

Each CVE ID is listed for its affected package group; IDs can repeat across groups. Versions are the installed and fixed values reported by the scan. Package duplicates remain separate findings in the JSON.

| Package | CVE | Installed | Fixed in |
| --- | --- | --- | --- |
| `stdlib` | CVE-2026-111943 | Go 1.26.7 | 1.26.10, 1.27.3 |
| `stdlib` | CVE-2026-78667 | Go 1.26.7 | 1.26.9, 1.27.2 |
| `stdlib` | CVE-2026-78669 | Go 1.26.7 | 1.26.9, 1.27.2 |
| `stdlib` | CVE-2026-97031 | Go 1.26.7 | 1.26.9, 1.27.2 |
| `stdlib` | CVE-2026-97044 | Go 1.27.3 | 1.26.12, 1.27.5 |
| `stdlib` | CVE-2026-97047 | Go 1.27.3 | 1.26.12, 1.27.5 |
| `stdlib` | CVE-2026-97048 | Go 1.27.3 | 1.26.12, 1.27.5 |
| `stdlib` | CVE-2026-97049 | Go 1.27.3 | 1.26.12, 1.27.5 |
| `stdlib` | CVE-2026-97050 | Go 1.27.3 | 1.27.5 |
| `stdlib` | CVE-2026-97053 | Go 1.27.3 | 1.26.12, 1.27.5 |
| `golang.org/x/net` | CVE-2026-78661 | v0.61.0 | v0.62.0 |
| `golang.org/x/net` | CVE-2026-78669 | v0.58.0 | v0.60.0 |
| `golang.org/x/net` | CVE-2026-97044 | v0.62.0 | v0.64.0 |
| `golang.org/x/net` | CVE-2026-97047 | v0.62.0 | v0.64.0 |
| `github.com/klauspost/compress` | CVE-2026-116591 | v1.20.0 | v1.20.2 |
| `github.com/grafana/tempo` | CVE-2026-21728 | v1.5.1-0.20260910130453-bcfe9f230c1d | 2.8.4, 2.9.2, 2.10.2 |
| `github.com/grafana/tempo` | CVE-2026-28377 | v1.5.1-0.20260910130453-bcfe9f230c1d | 2.10.3 |
| `github.com/openfga/openfga` | CVE-2026-137181 | v1.18.3 | v1.23.0 |
| `busybox`, `busybox-binsh`, `ssl_client` | CVE-2026-124747 | 1.37.0-r31 | 1.37.0-r35 |
| `busybox`, `busybox-binsh`, `ssl_client` | CVE-2026-140044 | 1.37.0-r31 | 1.37.0-r32 |
| `busybox`, `busybox-binsh`, `ssl_client` | CVE-2026-38754 | 1.37.0-r31 | 1.37.0-r33 |
| `libcrypto3`, `libssl3` | CVE-2026-107494 | 3.5.9-r0 | 3.5.10-r0 |
| `libcrypto3`, `libssl3` | CVE-2026-124709 | 3.5.9-r0 | 3.5.9-r2 |

## Upgrade scan comparison

Trivy 0.69.3 rescanned the final current pins on 2026-12-23. It reported 141 HIGH and zero CRITICAL instances. The database version was not reported. Counts also fell for the unchanged DCGM Exporter, so the scan-to-scan deltas cannot be attributed solely to the Prometheus and Grafana upgrades.

| Component | Baseline pin | Baseline HIGH | Current pin | Current HIGH | Change |
| --- | --- | ---: | --- | ---: | ---: |
| DCGM Exporter | `4.8.0-4.10.0-distroless` | 26 | `4.8.0-4.10.0-distroless` | 23 | -3; pin unchanged, scanner/database drift is possible |
| Prometheus | `v3.13.5` | 22 | `v3.13.6-distroless` | 12 | -10 across the image update and rescan; database version unavailable |
| Grafana | `13.3.2` | 150 | `13.3.3` | 106 | -44 across the image update and rescan; database version unavailable |

The current JSON reports and totals are in [SUMMARY.md](SUMMARY.md). The original JSON reports are preserved under [baseline/](baseline/).

## Disposition

The initial triage temporarily accepted findings while checking for compatible vendor releases. A package `FixedVersion` does not establish that a compatible upstream image is available or that an upgrade is safe for this stack. The DCGM Exporter is already at the latest upstream image. Prometheus was upgraded from `v3.13.5` to `v3.13.6-distroless` and Grafana from `13.3.2` to `13.3.3` on 2026-12-23. The user reports all post-upgrade smoke checks and the dashboard/Alerts review are complete. The final rescan reports 23 HIGH for exporter, 12 for Prometheus, and 106 for Grafana; compare with the baseline with the database-version caveat above.

The `maybe` ratings are conservative: package inventory is not a call-path analysis. Go's guidance recommends `govulncheck` to determine whether vulnerable functions are called; the container scan alone cannot establish that. The Go advisories describe the specific path conditions for [CVE-2026-97044](https://pkg.go.dev/vuln/GO-2026-7051), [CVE-2026-97047](https://pkg.go.dev/vuln/GO-2026-7052), and [CVE-2026-78669](https://pkg.go.dev/vuln/GO-2026-6611). The gRPC advisory requires an xDS server, which this compose config does not configure ([CVE-2026-84445](https://pkg.go.dev/vuln/GO-2026-6443)).

Baseline source reports: [DCGM Exporter](baseline/dcgm-exporter-trivy.json), [Prometheus](baseline/prometheus-trivy.json), and [Grafana](baseline/grafana-trivy.json). Current source reports: [DCGM Exporter](dcgm-exporter-trivy.json), [Prometheus](prometheus-trivy.json), and [Grafana](grafana-trivy.json). Current totals are in [SUMMARY.md](SUMMARY.md).
