#!/usr/bin/env python3
"""Check the live observability stack after changing one image pin."""

import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request


PROM = "http://127.0.0.1:9090"
EXPORTER = "http://127.0.0.1:9400/metrics"
BASELINE = "evidence/upgrade/baseline-families.txt"
failed = False


def grafana_port():
    port = os.environ.get("GRAFANA_PORT")
    if not port:
        try:
            with open(".env", encoding="utf-8") as handle:
                for line in handle:
                    key, separator, value = line.partition("=")
                    if separator and key.strip() == "GRAFANA_PORT":
                        port = value.strip().strip("\"'")
                        break
        except FileNotFoundError:
            pass
    return port or "3000"


GRAFANA = f"http://127.0.0.1:{grafana_port()}/api/health"


def get(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return response.read().decode()


def check(name, fn):
    global failed
    try:
        ok, detail = fn()
    except Exception as exc:
        ok, detail = False, repr(exc)
    print(("PASS  " if ok else "FAIL  ") + name + (" - " + detail if detail else ""))
    failed = failed or not ok


def families():
    return sorted({line.split()[2] for line in get(EXPORTER).splitlines() if line.startswith("# HELP ")})


def exporter_serving():
    current = families()
    return bool(current), f"{len(current)} metric families"


def metric_names_unchanged():
    try:
        with open(BASELINE, encoding="utf-8") as handle:
            baseline = set(handle.read().split())
    except FileNotFoundError:
        return False, f"missing {BASELINE}"
    current = set(families())
    added, removed = sorted(current - baseline), sorted(baseline - current)
    return not (added or removed), f"added={added} removed={removed}"


def targets_up():
    targets = json.loads(get(PROM + "/api/v1/targets"))["data"]["activeTargets"]
    down = [target["scrapeUrl"] for target in targets if target["health"] != "up"]
    return bool(targets) and not down, f"{len(targets)} targets, down={down}"


def rules_healthy():
    groups = json.loads(get(PROM + "/api/v1/rules"))["data"]["groups"]
    rules = [rule for group in groups for rule in group["rules"]]
    unhealthy = [rule["name"] for rule in rules if rule.get("health") != "ok"]
    return bool(rules) and not unhealthy, f"{len(rules)} rules, unhealthy={unhealthy}"


def data_flows():
    query = urllib.parse.urlencode({"query": "DCGM_FI_DEV_GPU_UTIL_RATIO"})
    result = json.loads(get(PROM + "/api/v1/query?" + query))["data"]["result"]
    return bool(result), f"{len(result)} GPU utilization series"


def grafana_healthy():
    health = json.loads(get(GRAFANA))
    return health.get("database") == "ok", f"version {health.get('version', 'unknown')}"


def promtool_tests():
    result = subprocess.run(["bash", "scripts/promtool.sh"], capture_output=True, text=True)
    output = (result.stdout or result.stderr).strip().splitlines()
    return result.returncode == 0, output[-1] if output else "no output"


check("exporter serving metrics", exporter_serving)
check("metric family names match baseline", metric_names_unchanged)
check("Prometheus targets up", targets_up)
check("alert rules loaded and healthy", rules_healthy)
check("Prometheus queries return GPU data", data_flows)
check("Grafana healthy", grafana_healthy)
check("promtool rule tests pass", promtool_tests)
sys.exit(1 if failed else 0)
