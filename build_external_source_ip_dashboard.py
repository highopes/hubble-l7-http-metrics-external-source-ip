#!/usr/bin/env python3
import json
from pathlib import Path


DASHBOARD_PATH = Path("hubble-l7-http-metrics-external-source-ip.json")
CONFIGMAP_PATH = Path("hubble-l7-http-metrics-external-source-ip-configmap.yaml")

DATASOURCE = {"type": "prometheus", "uid": "${DS_PROMETHEUS}"}

REQUEST_MATCHERS = (
    'cluster=~"${cluster}", '
    'destination_namespace=~"${destination_namespace}", '
    'destination_workload=~"${destination_workload}", '
    'reporter=~"${reporter}", '
    'source=~"${source_identity}", '
    'source_ip=~"${source_ip}", '
    'source_ip!=""'
)


def thresholds():
    return {
        "mode": "absolute",
        "steps": [
            {"color": "green", "value": None},
            {"color": "red", "value": 80},
        ],
    }


def stat_panel(panel_id, title, expr, unit, x, y, w=8, h=5):
    return {
        "datasource": DATASOURCE,
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "thresholds"},
                "mappings": [],
                "thresholds": thresholds(),
                "unit": unit,
            },
            "overrides": [],
        },
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "id": panel_id,
        "options": {
            "colorMode": "value",
            "graphMode": "area",
            "justifyMode": "auto",
            "orientation": "auto",
            "reduceOptions": {
                "calcs": ["lastNotNull"],
                "fields": "",
                "values": False,
            },
            "textMode": "auto",
        },
        "pluginVersion": "9.4.7",
        "targets": [
            {
                "datasource": DATASOURCE,
                "editorMode": "code",
                "exemplar": False,
                "expr": expr,
                "interval": "",
                "range": True,
                "refId": "A",
            }
        ],
        "title": title,
        "type": "stat",
    }


def timeseries_panel(panel_id, title, targets, unit, x, y, w=12, h=10):
    return {
        "datasource": DATASOURCE,
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "palette-classic"},
                "custom": {
                    "axisCenteredZero": False,
                    "axisColorMode": "text",
                    "axisLabel": "",
                    "axisPlacement": "auto",
                    "barAlignment": 0,
                    "drawStyle": "line",
                    "fillOpacity": 0,
                    "gradientMode": "none",
                    "hideFrom": {"legend": False, "tooltip": False, "viz": False},
                    "lineInterpolation": "linear",
                    "lineWidth": 1,
                    "pointSize": 5,
                    "scaleDistribution": {"type": "linear"},
                    "showPoints": "auto",
                    "spanNulls": False,
                    "stacking": {"group": "A", "mode": "none"},
                    "thresholdsStyle": {"mode": "off"},
                },
                "mappings": [],
                "min": 0,
                "thresholds": thresholds(),
                "unit": unit,
            },
            "overrides": [],
        },
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "id": panel_id,
        "options": {
            "legend": {
                "calcs": ["min", "max", "mean", "lastNotNull"],
                "displayMode": "table",
                "placement": "bottom",
                "showLegend": True,
            },
            "tooltip": {"mode": "single", "sort": "none"},
        },
        "pluginVersion": "9.4.7",
        "targets": targets,
        "title": title,
        "type": "timeseries",
    }


def target(expr, legend, ref_id="A", exemplar=False):
    return {
        "datasource": DATASOURCE,
        "editorMode": "code",
        "exemplar": exemplar,
        "expr": expr,
        "interval": "",
        "legendFormat": legend,
        "range": True,
        "refId": ref_id,
    }


def row(panel_id, title, y):
    return {
        "collapsed": False,
        "gridPos": {"h": 1, "w": 24, "x": 0, "y": y},
        "id": panel_id,
        "panels": [],
        "title": title,
        "type": "row",
    }


def query_variable(name, label, query, include_all=False, multi=False, current=None, sort=2):
    variable = {
        "current": current or {},
        "datasource": DATASOURCE,
        "definition": query,
        "hide": 0,
        "includeAll": include_all,
        "label": label,
        "multi": multi,
        "name": name,
        "options": [],
        "query": {"query": query, "refId": "StandardVariableQuery"},
        "refresh": 1,
        "regex": "",
        "skipUrlSync": False,
        "sort": sort,
        "type": "query",
    }
    if include_all:
        variable["allValue"] = ".*"
    return variable


def custom_variable(name, label, values, current):
    return {
        "allValue": ".*",
        "current": {"selected": False, "text": current, "value": current},
        "hide": 0,
        "includeAll": True,
        "label": label,
        "multi": True,
        "name": name,
        "options": [
            {"selected": value in current, "text": value, "value": value}
            for value in values
        ],
        "query": ",".join(values),
        "queryValue": "",
        "skipUrlSync": False,
        "type": "custom",
    }


def dashboard():
    request_rate = (
        "round(sum(rate(hubble_http_requests_total{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])), 0.001)"
    )
    success_rate = (
        "sum(rate(hubble_http_requests_total{"
        f"{REQUEST_MATCHERS}"
        ', status!~"5.*"}[$__rate_interval]))\n/\n'
        "sum(rate(hubble_http_requests_total{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval]))"
    )
    avg_duration = (
        "sum(rate(hubble_http_request_duration_seconds_sum{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval]))\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_count{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval]))"
    )
    avg_duration_by_source_ip = (
        "sum(rate(hubble_http_request_duration_seconds_sum{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (source, source_ip)\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_count{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (source, source_ip)"
    )
    avg_duration_by_source_ip_destination = (
        "sum(rate(hubble_http_request_duration_seconds_sum{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (source, source_ip, destination_workload)\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_count{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (source, source_ip, destination_workload)"
    )
    avg_duration_by_destination = (
        "sum(rate(hubble_http_request_duration_seconds_sum{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (destination_namespace, destination_workload)\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_count{"
        f"{REQUEST_MATCHERS}"
        "}[$__rate_interval])) by (destination_namespace, destination_workload)"
    )
    over_10s_ratio_by_source_ip_destination = (
        "clamp_min(\n"
        "  sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="+Inf"}[$__rate_interval])) by (source, source_ip, destination_workload)\n'
        "  -\n"
        "  sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="10.0"}[$__rate_interval])) by (source, source_ip, destination_workload),\n'
        "  0\n"
        ")\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="+Inf"}[$__rate_interval])) by (source, source_ip, destination_workload)'
    )
    over_10s_ratio_by_destination = (
        "clamp_min(\n"
        "  sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="+Inf"}[$__rate_interval])) by (destination_namespace, destination_workload)\n'
        "  -\n"
        "  sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="10.0"}[$__rate_interval])) by (destination_namespace, destination_workload),\n'
        "  0\n"
        ")\n/\n"
        "sum(rate(hubble_http_request_duration_seconds_bucket{"
        f"{REQUEST_MATCHERS}"
        ', le="+Inf"}[$__rate_interval])) by (destination_namespace, destination_workload)'
    )

    panels = [
        row(1, "General", 0),
        stat_panel(2, "External Incoming Request Volume", request_rate, "reqps", 0, 1),
        stat_panel(3, "External Incoming Success Rate (non-5xx)", success_rate, "percentunit", 8, 1),
        stat_panel(4, "External Incoming Average Duration", avg_duration, "s", 16, 1),
        row(10, "Requests by External Source IP", 6),
        timeseries_panel(
            11,
            "Incoming Requests by Source IP and Response Code",
            [
                target(
                    "round(sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    "}[$__rate_interval])) by (source, source_ip, destination_workload, method, status), 0.001)",
                    "{{ source }} {{ source_ip }} -> {{ destination_workload }} {{ method }} {{ status }}",
                )
            ],
            "reqps",
            0,
            7,
        ),
        timeseries_panel(
            12,
            "Incoming Success Rate by Source IP",
            [
                target(
                    "sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    ', status!~"5.*"}[$__rate_interval])) by (source, source_ip)\n/\n'
                    "sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    "}[$__rate_interval])) by (source, source_ip)",
                    "{{ source }} {{ source_ip }}",
                )
            ],
            "percentunit",
            12,
            7,
        ),
        timeseries_panel(
            13,
            "Average Duration by Source IP",
            [
                target(
                    avg_duration_by_source_ip,
                    "{{ source }} {{ source_ip }} avg",
                ),
            ],
            "s",
            0,
            17,
        ),
        timeseries_panel(
            14,
            "Average Duration by Source IP and Destination",
            [
                target(
                    avg_duration_by_source_ip_destination,
                    "{{ source }} {{ source_ip }} -> {{ destination_workload }} avg",
                )
            ],
            "s",
            12,
            17,
        ),
        timeseries_panel(
            15,
            "Requests Over 10s Ratio by Source IP and Destination",
            [
                target(
                    over_10s_ratio_by_source_ip_destination,
                    "{{ source }} {{ source_ip }} -> {{ destination_workload }} >10s",
                )
            ],
            "percentunit",
            0,
            27,
            24,
            8,
        ),
        row(20, "Requests by Destination Workload", 35),
        timeseries_panel(
            21,
            "Incoming Requests by Destination Workload and Response Code",
            [
                target(
                    "round(sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    "}[$__rate_interval])) by (destination_namespace, destination_workload, method, status), 0.001)",
                    "{{ destination_namespace }}/{{ destination_workload }} {{ method }} {{ status }}",
                )
            ],
            "reqps",
            0,
            36,
        ),
        timeseries_panel(
            22,
            "Incoming Success Rate by Destination Workload",
            [
                target(
                    "sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    ', status!~"5.*"}[$__rate_interval])) by (destination_namespace, destination_workload)\n/\n'
                    "sum(rate(hubble_http_requests_total{"
                    f"{REQUEST_MATCHERS}"
                    "}[$__rate_interval])) by (destination_namespace, destination_workload)",
                    "{{ destination_namespace }}/{{ destination_workload }}",
                )
            ],
            "percentunit",
            12,
            36,
        ),
        timeseries_panel(
            23,
            "Average Duration by Destination Workload",
            [
                target(
                    avg_duration_by_destination,
                    "{{ destination_namespace }}/{{ destination_workload }} avg",
                ),
            ],
            "s",
            0,
            46,
        ),
        timeseries_panel(
            24,
            "Requests Over 10s Ratio by Destination Workload",
            [
                target(
                    over_10s_ratio_by_destination,
                    "{{ destination_namespace }}/{{ destination_workload }} >10s",
                )
            ],
            "percentunit",
            12,
            46,
        ),
    ]

    variables = [
        {
            "current": {},
            "hide": 0,
            "includeAll": False,
            "label": "Prometheus",
            "multi": False,
            "name": "DS_PROMETHEUS",
            "options": [],
            "query": "prometheus",
            "queryValue": "",
            "refresh": 1,
            "regex": "",
            "skipUrlSync": False,
            "type": "datasource",
        },
        query_variable(
            "cluster",
            "Cluster",
            "label_values(hubble_http_requests_total, cluster)",
        ),
        query_variable(
            "destination_namespace",
            "Destination Namespace",
            'label_values(hubble_http_requests_total{cluster=~"${cluster}"}, destination_namespace)',
            current={"selected": False, "text": "ai-serving", "value": "ai-serving"},
        ),
        query_variable(
            "destination_workload",
            "Destination Workload",
            'label_values(hubble_http_requests_total{cluster=~"${cluster}", destination_namespace=~"${destination_namespace}"}, destination_workload)',
            include_all=True,
            multi=True,
            current={"selected": False, "text": "All", "value": "$__all"},
        ),
        query_variable(
            "reporter",
            "Reporter",
            "label_values(hubble_http_requests_total, reporter)",
            current={"selected": False, "text": "server", "value": "server"},
            sort=0,
        ),
        custom_variable(
            "source_identity",
            "Source Identity",
            ["reserved:world", "reserved:remote-node"],
            ["reserved:world", "reserved:remote-node"],
        ),
        query_variable(
            "source_ip",
            "Source IP",
            'label_values(hubble_http_requests_total{cluster=~"${cluster}", destination_namespace=~"${destination_namespace}", destination_workload=~"${destination_workload}", reporter=~"${reporter}", source=~"${source_identity}", source_ip!=""}, source_ip)',
            include_all=True,
            multi=True,
            current={"selected": False, "text": "All", "value": "$__all"},
            sort=2,
        ),
    ]

    return {
        "__inputs": [
            {
                "name": "DS_PROMETHEUS",
                "label": "prometheus",
                "description": "",
                "type": "datasource",
                "pluginId": "prometheus",
                "pluginName": "Prometheus",
            }
        ],
        "__elements": {},
        "__requires": [
            {"type": "grafana", "id": "grafana", "name": "Grafana", "version": "9.4.7"},
            {"type": "datasource", "id": "prometheus", "name": "Prometheus", "version": "1.0.0"},
            {"type": "panel", "id": "stat", "name": "Stat", "version": ""},
            {"type": "panel", "id": "timeseries", "name": "Time series", "version": ""},
        ],
        "annotations": {
            "list": [
                {
                    "builtIn": 1,
                    "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                    "enable": True,
                    "hide": True,
                    "iconColor": "rgba(0, 211, 255, 1)",
                    "name": "Annotations & Alerts",
                    "target": {
                        "limit": 100,
                        "matchAny": False,
                        "tags": [],
                        "type": "dashboard",
                    },
                    "type": "dashboard",
                }
            ]
        },
        "editable": True,
        "fiscalYearStartMonth": 0,
        "graphTooltip": 1,
        "id": None,
        "links": [],
        "liveNow": False,
        "panels": panels,
        "refresh": "30s",
        "revision": 1,
        "schemaVersion": 38,
        "style": "dark",
        "tags": ["hubble", "cilium", "external-source-ip"],
        "templating": {"list": variables},
        "time": {"from": "now-6h", "to": "now"},
        "timepicker": {},
        "timezone": "",
        "title": "Hubble L7 HTTP Metrics by External Source IP",
        "uid": "hubble-l7-external-source-ip",
        "version": 1,
        "weekStart": "",
    }


def configmap_yaml(dashboard_json):
    indented_dashboard = "\n".join(f"    {line}" for line in dashboard_json.splitlines())
    return (
        "apiVersion: v1\n"
        "kind: ConfigMap\n"
        "metadata:\n"
        "  name: hubble-l7-http-metrics-external-source-ip\n"
        "  namespace: fsomonitor\n"
        "  annotations:\n"
        "    grafana_folder: Hubble\n"
        "  labels:\n"
        "    grafana_dashboard: \"1\"\n"
        "    release: fsomonitor\n"
        "    app.kubernetes.io/name: hubble\n"
        "    app.kubernetes.io/part-of: cilium\n"
        "    k8s-app: hubble\n"
        "data:\n"
        "  hubble-l7-http-metrics-external-source-ip.json: |\n"
        f"{indented_dashboard}\n"
    )


def main():
    rendered = json.dumps(dashboard(), indent=2)
    DASHBOARD_PATH.write_text(rendered + "\n", encoding="utf-8")
    CONFIGMAP_PATH.write_text(configmap_yaml(rendered), encoding="utf-8")
    print(DASHBOARD_PATH)
    print(CONFIGMAP_PATH)


if __name__ == "__main__":
    main()
