#!/usr/bin/env python3
"""Static validation for the provisioned GPU Overview dashboard."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_PATH = ROOT / 'grafana/dashboards/gpu-overview.json'
PROVIDER_PATH = ROOT / 'grafana/provisioning/dashboards/dashboards.yml'
COMPOSE_PATH = ROOT / 'compose.yaml'
METRICS_PATH = ROOT / 'evidence/raw-metrics/day1-metrics-raw.txt'
EXPECTED_UID = 'prometheus-gpu-stack'
METRIC_PATTERN = re.compile(r'\bDCGM_FI_[A-Z0-9_]+\b')

errors = []

def fail(message):
    errors.append(message)

def read_text(path, label):
    try:
        return path.read_text(encoding='utf-8')
    except OSError as exc:
        fail(f'{label}: cannot read {path.relative_to(ROOT)}: {exc}')
        return ''

raw_metrics = read_text(METRICS_PATH, 'metrics source')
raw_families = set(re.findall(r'^# HELP (DCGM_FI_[A-Z0-9_]+)\b', raw_metrics, re.MULTILINE))
dashboard_text = read_text(DASHBOARD_PATH, 'dashboard')
try:
    dashboard = json.loads(dashboard_text)
except json.JSONDecodeError as exc:
    dashboard = None
    fail(f'dashboard JSON does not parse: line {exc.lineno}, column {exc.colno}: {exc.msg}')

if dashboard is not None:
    if 'id' in dashboard:
        fail('dashboard root must not contain an id field')
    if 'version' in dashboard:
        fail('dashboard root must not contain a version field')

    serialized = json.dumps(dashboard, ensure_ascii=False)
    if re.search(r'GPU-[0-9a-f]{8}-', serialized, re.IGNORECASE):
        fail('dashboard contains a GPU UUID-like string')

    def datasource_refs(value, path='$'):
        if isinstance(value, dict):
            ds = value.get('datasource')
            if isinstance(ds, dict):
                if ds.get('uid') != EXPECTED_UID or ds.get('type') != 'prometheus':
                    fail(f'{path}.datasource must use prometheus uid {EXPECTED_UID}')
            for key, child in value.items():
                datasource_refs(child, f'{path}.{key}')
        elif isinstance(value, list):
            for index, child in enumerate(value):
                datasource_refs(child, f'{path}[{index}]')

    datasource_refs(dashboard)
    panels = dashboard.get('panels')
    if not isinstance(panels, list):
        panels = []
        fail('dashboard panels must be a list')

    ids = set()
    rectangles = []
    panel_labels = {}
    for index, panel in enumerate(panels):
        label = panel.get('title', f'panel index {index}') if isinstance(panel, dict) else f'panel index {index}'
        if not isinstance(panel, dict):
            fail(f'{label}: panel must be an object')
            continue
        pid = panel.get('id')
        if pid is None:
            fail(f'{label}: panel has no id')
        elif pid in ids:
            fail(f'{label}: duplicate panel id {pid}')
        else:
            ids.add(pid)
        panel_labels[id(panel)] = label
        if not panel.get('title'):
            fail(f'{label}: panel title is required')
        if not panel.get('description'):
            fail(f'{label}: panel description is required')
        panel_ds = panel.get('datasource')
        if not isinstance(panel_ds, dict) or panel_ds.get('uid') != EXPECTED_UID or panel_ds.get('type') != 'prometheus':
            fail(f'{label}: panel datasource must use prometheus uid {EXPECTED_UID}')
        unit = panel.get('fieldConfig', {}).get('defaults', {}).get('unit')
        if not unit:
            fail(f'{label}: explicit field unit is required')

        grid = panel.get('gridPos')
        if not isinstance(grid, dict):
            fail(f'{label}: gridPos is required')
            continue
        x, y, w, h = (grid.get(name) for name in ('x', 'y', 'w', 'h'))
        if not all(isinstance(value, int) for value in (x, y, w, h)) or x < 0 or y < 0 or w <= 0 or h <= 0:
            fail(f'{label}: gridPos must use non-negative x/y and positive integer w/h')
            continue
        if x + w > 24:
            fail(f'{label}: gridPos exceeds the 24-column dashboard (x={x}, w={w})')
        rectangles.append((label, x, y, w, h))

        targets = panel.get('targets', [])
        if not isinstance(targets, list):
            fail(f'{label}: targets must be a list')
            continue
        for target_index, target in enumerate(targets):
            target_label = f'{label} target {target.get("refId", target_index)}' if isinstance(target, dict) else f'{label} target {target_index}'
            if not isinstance(target, dict):
                fail(f'{target_label}: target must be an object')
                continue
            ds = target.get('datasource')
            if not isinstance(ds, dict) or ds.get('uid') != EXPECTED_UID or ds.get('type') != 'prometheus':
                fail(f'{target_label}: datasource must use prometheus uid {EXPECTED_UID}')
            expr = target.get('expr')
            if not isinstance(expr, str) or not expr:
                fail(f'{target_label}: PromQL expr is required')
                continue
            if not re.search(r'gpu\s*=~\s*"\$gpu"', expr):
                fail(f'{target_label}: expr must filter with gpu=~"$gpu"')
            metric_tokens = METRIC_PATTERN.findall(expr)
            filtered_metrics = re.findall(r'DCGM_FI_[A-Z0-9_]+\s*\{[^}]*\bgpu\s*=~\s*"\$gpu"', expr)
            if len(filtered_metrics) < len(metric_tokens):
                fail(f'{target_label}: each metric selector in expr must filter gpu=~"$gpu"')
            for metric in metric_tokens:
                if metric not in raw_families:
                    fail(f'{target_label}: metric {metric} is absent from the Day 1 raw metrics')
            legend = target.get('legendFormat', '')
            if re.search(r'\bUUID\b', expr, re.IGNORECASE):
                fail(f'{target_label}: expr must not use the UUID label')
            if isinstance(legend, str) and re.search(r'\bUUID\b', legend, re.IGNORECASE):
                fail(f'{target_label}: legend must not use the UUID label')
            if not isinstance(legend, str) or '{{modelName}} gpu{{gpu}}' not in legend:
                fail(f'{target_label}: legend must include {{modelName}} gpu{{gpu}}')

    for left in range(len(rectangles)):
        name_a, x_a, y_a, w_a, h_a = rectangles[left]
        for right in range(left + 1, len(rectangles)):
            name_b, x_b, y_b, w_b, h_b = rectangles[right]
            overlaps = x_a < x_b + w_b and x_b < x_a + w_a and y_a < y_b + h_b and y_b < y_a + h_a
            if overlaps:
                fail(f'gridPos overlap: {name_a} intersects {name_b}')

    variables = dashboard.get('templating', {}).get('list', [])
    gpu_variables = [v for v in variables if isinstance(v, dict) and v.get('name') == 'gpu']
    if len(gpu_variables) != 1:
        fail('dashboard must define exactly one gpu template variable')
    else:
        gpu = gpu_variables[0]
        query = gpu.get('query', {})
        query_text = query.get('query') if isinstance(query, dict) else query
        expected_query = 'label_values(DCGM_FI_DEV_GPU_UTIL_RATIO, gpu)'
        if query_text != expected_query:
            fail(f'gpu variable query must be exactly {expected_query}')
        if not gpu.get('multi') or not gpu.get('includeAll'):
            fail('gpu variable must enable multi-select and include All')
        ds = gpu.get('datasource')
        if not isinstance(ds, dict) or ds.get('uid') != EXPECTED_UID or ds.get('type') != 'prometheus':
            fail(f'gpu variable datasource must use prometheus uid {EXPECTED_UID}')

    def panel_by_id(panel_id):
        return next((panel for panel in panels if isinstance(panel, dict) and panel.get('id') == panel_id), None)

    utilization = panel_by_id(7)
    if utilization is None or utilization.get('title') != 'GPU utilization (DCGM_FI_DEV_GPU_UTIL_RATIO)':
        fail('panel 7 must identify DCGM_FI_DEV_GPU_UTIL_RATIO in its title')
    elif [target.get('expr') for target in utilization.get('targets', []) if isinstance(target, dict)] != [
        'DCGM_FI_DEV_GPU_UTIL_RATIO{gpu=~"$gpu"}'
    ]:
        fail('panel 7 must use only the available DCGM_FI_DEV_GPU_UTIL_RATIO series')

    memory = panel_by_id(8)
    if memory is None:
        fail('panel 8 must show GPU memory in MiB and percent used')
    else:
        memory_fields = memory.get('fieldConfig', {})
        if memory_fields.get('defaults', {}).get('unit') != 'mebibytes':
            fail('panel 8 default unit must be mebibytes')
        targets = {
            target.get('refId'): target.get('expr')
            for target in memory.get('targets', [])
            if isinstance(target, dict)
        }
        if targets.get('A') != 'DCGM_FI_DEV_FB_USED_BYTES{gpu=~"$gpu"} / 1048576':
            fail('panel 8 query A must show framebuffer used in MiB')
        if targets.get('B') != (
            '100 * DCGM_FI_DEV_FB_USED_BYTES{gpu=~"$gpu"} / '
            '(DCGM_FI_DEV_FB_USED_BYTES{gpu=~"$gpu"} + DCGM_FI_DEV_FB_FREE_BYTES{gpu=~"$gpu"})'
        ):
            fail('panel 8 query B must show percent of allocatable framebuffer memory')
        percent_override = next(
            (
                override for override in memory_fields.get('overrides', [])
                if override.get('matcher', {}).get('id') == 'byFrameRefID'
                and override.get('matcher', {}).get('options') == 'B'
            ),
            {},
        )
        percent_properties = {
            prop.get('id'): prop.get('value')
            for prop in percent_override.get('properties', [])
        }
        if percent_properties.get('unit') != 'percent' or percent_properties.get('max') != 100:
            fail('panel 8 query B must use a 0-100 percent unit')
        if percent_properties.get('custom.axisPlacement') != 'right':
            fail('panel 8 percent series must use the right axis')

    if dashboard.get('refresh') != '5s':
        fail('dashboard refresh interval must be 5s')

provider_text = read_text(PROVIDER_PATH, 'dashboard provider')
provider_names = re.findall(r'^\s*-\s*name:\s*([^\s#]+)', provider_text, re.MULTILINE)
if provider_names != ['gpu-observability']:
    fail('dashboards.yml must define exactly one provider named gpu-observability')
provider_path_match = re.search(r'^\s+path:\s*([^\s#]+)', provider_text, re.MULTILINE)
provider_mount = provider_path_match.group(1) if provider_path_match else None
if provider_mount is None:
    fail('dashboards.yml must define options.path')

compose_text = read_text(COMPOSE_PATH, 'compose file')
mounts = re.findall(r'^\s*-\s*(\./[^:]+):(/[^:]+)(?::[^\s]*)?\s*$', compose_text, re.MULTILINE)
dashboard_mounts = [destination for source, destination in mounts if source == './grafana/dashboards']
if len(dashboard_mounts) != 1:
    fail('compose.yaml must mount ./grafana/dashboards exactly once')
elif provider_mount != dashboard_mounts[0]:
    fail(f'dashboards.yml options.path {provider_mount!r} does not equal compose dashboard mount {dashboard_mounts[0]!r}')

if errors:
    for error in errors:
        print(f'FAIL: {error}', file=sys.stderr)
    print(f'FAIL: {len(errors)} dashboard validation error(s)', file=sys.stderr)
    sys.exit(1)

print(f'PASS: dashboard JSON parses; {len(ids)} unique panel ids; datasource uid is {EXPECTED_UID}; no UUID-like identifiers or UUID label use; grid fits 24 columns without overlap; utilization, memory, and refresh requirements pass; query metrics are present in Day 1 evidence; dashboard provider path matches compose mount.')
