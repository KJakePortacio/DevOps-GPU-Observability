# Grafana provisioning

`datasources/prometheus.yml` provisions the Prometheus datasource with the stable UID `prometheus-gpu-stack`. `dashboards/dashboards.yml` provisions the `gpu-observability` file provider, which loads dashboard JSON from `/etc/grafana/dashboards` (mounted from `./grafana/dashboards` in `compose.yaml`).
