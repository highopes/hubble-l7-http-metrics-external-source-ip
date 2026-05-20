# Hubble L7 HTTP Metrics by External Source IP

This repository contains a Grafana dashboard for Cilium Hubble HTTP L7 visibility where the client is outside the Kubernetes workload model. It is intended to complement the Cilium/Isovalent Helm-provided `Hubble L7 HTTP Metrics by Workload` dashboard.

The dashboard files are:

- `hubble-l7-http-metrics-external-source-ip.json`: Grafana dashboard JSON.
- `hubble-l7-http-metrics-external-source-ip-configmap.yaml`: Kubernetes ConfigMap for Grafana sidecar dashboard discovery.
- `build_external_source_ip_dashboard.py`: generator used to render both files.

## Problem

The Helm-provided `Hubble L7 HTTP Metrics by Workload` dashboard is organized around Kubernetes workload identity. It uses variables such as `source_namespace`, `source_workload`, `destination_namespace`, and `destination_workload`.

That works well for pod-to-pod or workload-to-workload traffic, but it is awkward for external clients:

- An external client IP is not a Kubernetes workload.
- Hubble may identify the source as `reserved:world` or `reserved:remote-node`.
- `source_namespace` and `source_workload` can be empty or not useful for external clients.
- The original dashboard has no `source_ip` selector, so external clients such as Splunk, API clients, jump hosts, or load balancer sources are hard to isolate.

In the observed environment, Cilium Enterprise was configured with Hubble HTTP metrics including `source_ip`, but the stock workload dashboard still did not expose source IP as a first-class dimension.

## Solution

This dashboard keeps the destination workload perspective from the original dashboard, but changes the source perspective to `source_ip`.

The core Prometheus labels used by this dashboard are:

- `source`
- `source_ip`
- `destination_namespace`
- `destination_workload`
- `method`
- `status`
- `reporter`
- `traffic_direction`

The dashboard defaults to external-like Cilium identities:

- `reserved:world`
- `reserved:remote-node`

These are exposed through the `Source Identity` variable. If `Source Identity` is changed to `All`, the dashboard can also show traffic from workload sources that have `source_ip`, but the panel names and grouping are optimized for external IP analysis rather than workload-to-workload readability.

## Prerequisites

### Cilium and Hubble

Cilium must expose Hubble HTTP L7 metrics. The important part is that `httpV2` includes `source_ip` and destination workload labels.

Example Helm values:

```yaml
hubble:
  metrics:
    enableOpenMetrics: true
    enabled:
      - "httpV2:exemplars=true;labelsContext=source_ip,source_namespace,source_workload,destination_ip,destination_namespace,destination_workload,traffic_direction;sourceContext=workload-name|reserved-identity;destinationContext=workload-name|reserved-identity"
    serviceMonitor:
      enabled: true
```

The current environment used a larger metrics set, but this dashboard specifically depends on the Hubble HTTP V2 metrics:

- `hubble_http_requests_total`
- `hubble_http_request_duration_seconds_sum`
- `hubble_http_request_duration_seconds_count`
- `hubble_http_request_duration_seconds_bucket`

### L7 visibility

Hubble can only produce HTTP L7 metrics when Cilium/Envoy sees and parses HTTP traffic. Common ways this happens include Cilium L7 policy, Ingress/Gateway API paths, or explicit L7 visibility/proxy configuration.

Important constraints:

- Plain HTTP can be parsed.
- HTTPS passthrough cannot be parsed as HTTP unless TLS is terminated before or at the Cilium/Envoy visibility point.
- Streaming responses are accounted for when the response completes; long-running requests may appear late in duration metrics.

### Prometheus

Prometheus must scrape the Cilium/Hubble metrics endpoint. In the current environment this was done by enabling Cilium's ServiceMonitor with the `release: fsomonitor` label.

### Grafana dashboard sidecar

The provided ConfigMap assumes a Grafana sidecar that watches ConfigMaps with:

```yaml
labels:
  grafana_dashboard: "1"
annotations:
  grafana_folder: Hubble
```

The example namespace is `fsomonitor`. Change the namespace, labels, or folder annotation if your Grafana deployment uses different discovery settings.

## Installation

### Option 1: Apply the provided ConfigMap

```bash
kubectl apply -f hubble-l7-http-metrics-external-source-ip-configmap.yaml
```

For the current cluster this creates or updates:

```text
ConfigMap: hubble-l7-http-metrics-external-source-ip
Namespace: fsomonitor
Folder: Hubble
Label: grafana_dashboard=1
```

Grafana's dashboard sidecar should then write the dashboard file into its dashboard directory and Grafana should load it automatically.

### Option 2: Import JSON manually

Import this file directly in Grafana:

```text
hubble-l7-http-metrics-external-source-ip.json
```

Select the Prometheus datasource during import.

### Regenerate the dashboard files

If you change panel layout, variables, labels, or namespace, update the generator and run:

```bash
python3 build_external_source_ip_dashboard.py
```

Then apply the generated ConfigMap again:

```bash
kubectl apply -f hubble-l7-http-metrics-external-source-ip-configmap.yaml
```

## Validation

Check that Hubble HTTP metrics have `source_ip`:

```promql
count by (source, source_ip, destination_namespace, destination_workload) (
  hubble_http_requests_total{source_ip!="", destination_namespace="ai-serving"}
)
```

Check that duration metrics also have `source_ip`:

```promql
count by (source, source_ip) (
  hubble_http_request_duration_seconds_count{source_ip!="", destination_namespace="ai-serving"}
)
```

Check average duration by destination workload:

```promql
sum(rate(hubble_http_request_duration_seconds_sum{source_ip!="", destination_namespace="ai-serving"}[5m]))
by (destination_workload)
/
sum(rate(hubble_http_request_duration_seconds_count{source_ip!="", destination_namespace="ai-serving"}[5m]))
by (destination_workload)
```

## Dashboard Variables

### Prometheus

Grafana datasource variable.

### Cluster

Filters by the `cluster` label from `hubble_http_requests_total`.

### Destination Namespace

Filters the Kubernetes namespace receiving the HTTP requests. The generated dashboard defaults to `ai-serving`.

### Destination Workload

Filters the destination workload. Defaults to `All`.

### Reporter

Filters the Hubble reporter. Defaults to `server`, which is usually the useful side for incoming requests to a destination workload.

### Source Identity

Filters Cilium source identity. Defaults to:

```text
reserved:world
reserved:remote-node
```

Use `All` if you want to include workload sources as well, though this dashboard is designed primarily for external-source analysis.

### Source IP

Filters by `source_ip`. Defaults to `All`.

## Panels

### External Incoming Request Volume

Shows total incoming request rate for the selected destination namespace/workload and source identity/IP filters.

Metric:

```promql
hubble_http_requests_total
```

### External Incoming Success Rate (non-5xx)

Shows the ratio of non-5xx responses over all responses for the selected traffic.

Metric:

```promql
hubble_http_requests_total
```

### External Incoming Average Duration

Shows true average request duration across the selected traffic.

This panel intentionally uses:

```promql
hubble_http_request_duration_seconds_sum
/
hubble_http_request_duration_seconds_count
```

It does not use `histogram_quantile()` because the Hubble histogram in this environment has a maximum finite bucket of `10s`.

### Incoming Requests by Source IP and Response Code

Breaks request rate down by:

- `source`
- `source_ip`
- `destination_workload`
- `method`
- `status`

Use this to identify which external IP is calling which workload and what HTTP status codes it receives.

### Incoming Success Rate by Source IP

Shows non-5xx success ratio grouped by external source IP.

### Average Duration by Source IP

Shows true average duration grouped by source IP.

This is useful when one external client is consistently slower than others.

### Average Duration by Source IP and Destination

Shows true average duration grouped by source IP and destination workload.

This is the main panel for answering questions such as:

```text
Which external IP is slow against which vLLM workload?
```

### Requests Over 10s Ratio by Source IP and Destination

Shows the ratio of requests whose duration exceeded the `10s` finite Hubble histogram bucket.

Formula:

```promql
(bucket{le="+Inf"} - bucket{le="10.0"}) / bucket{le="+Inf"}
```

This panel is a tail-latency indicator. It does not estimate P95/P99 above 10 seconds; it only tells you what fraction of completed requests exceeded 10 seconds.

### Incoming Requests by Destination Workload and Response Code

Breaks request rate down by destination workload, HTTP method, and status code.

### Incoming Success Rate by Destination Workload

Shows non-5xx success ratio grouped by destination workload.

### Average Duration by Destination Workload

Shows true average request duration grouped by destination workload.

This replaced the earlier P50/P95/P99 duration panel because percentile values were capped by the `10s` histogram bucket ceiling.

### Requests Over 10s Ratio by Destination Workload

Shows the ratio of requests over 10 seconds grouped by destination workload.

This is useful for LLM/vLLM workloads where normal request duration can exceed 10 seconds or even reach minutes.

## Duration Metric Caveat

The Hubble metric `hubble_http_request_duration_seconds_bucket` is a Prometheus histogram. In the current observed cluster, the largest finite bucket is:

```text
le="10.0"
```

The next bucket is:

```text
le="+Inf"
```

When most requests are longer than 10 seconds, `histogram_quantile()` cannot know whether they took 11 seconds, 30 seconds, or 2 minutes. It returns the maximum finite bucket boundary, which appears as `10s`.

For this reason, the dashboard avoids percentile panels for duration and instead uses:

- `_sum / _count` for true average duration.
- `(+Inf - 10s) / +Inf` for the fraction of requests over 10 seconds.

If you need accurate P95/P99 for requests longer than 10 seconds, use an application-level metric with wider buckets, or another metrics source that exports HTTP duration histograms with buckets appropriate for LLM serving latency.

## Source IP Caveats

The `source_ip` label is the IP seen by Cilium/Hubble at the visibility point. It may not always be the original client IP.

Common causes:

- Load balancer source NAT.
- NodePort or externalTrafficPolicy behavior.
- Reverse proxies.
- Intermediate gateways.
- Node-local routing where Cilium marks the source as `reserved:remote-node`.

For example, an external Splunk client might appear as the Splunk IP, a load balancer IP, a node IP, or another NAT address depending on the traffic path.

## Relationship to the Helm Dashboard

The stock `Hubble L7 HTTP Metrics by Workload` dashboard was installed by the Cilium/Isovalent Helm chart when Hubble dashboards were enabled.

This repository does not replace that Helm dashboard. It adds a separate dashboard focused on external source IP visibility.

Use both dashboards:

- Use the stock workload dashboard for workload-to-workload traffic.
- Use this dashboard for external-client-to-workload traffic.

## Cleanup

Remove the dashboard ConfigMap:

```bash
kubectl delete configmap hubble-l7-http-metrics-external-source-ip -n fsomonitor
```

Grafana's sidecar should remove the generated dashboard file after the ConfigMap is deleted.

