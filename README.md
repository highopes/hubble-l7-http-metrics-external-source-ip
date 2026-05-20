# Hubble L7 HTTP Metrics by External Source IP

这个仓库提供一个 Grafana dashboard，用于观察 Cilium Hubble HTTP L7 流量中“客户端不是 Kubernetes Workload”的场景。它用于补充 Cilium/Isovalent 通过 Helm 提供的 `Hubble L7 HTTP Metrics by Workload` dashboard。

仓库包含以下文件：

- `hubble-l7-http-metrics-external-source-ip.json`：Grafana dashboard JSON。
- `hubble-l7-http-metrics-external-source-ip-configmap.yaml`：供 Grafana sidecar 自动发现的 Kubernetes ConfigMap。
- `build_external_source_ip_dashboard.py`：用于生成上述两个文件的生成器。

## 问题背景

Helm 提供的 `Hubble L7 HTTP Metrics by Workload` dashboard 是围绕 Kubernetes Workload 身份组织的。它使用 `source_namespace`、`source_workload`、`destination_namespace`、`destination_workload` 等变量。

这对 pod-to-pod 或 workload-to-workload 流量很合适，但对外部客户端并不直观：

- 外部客户端 IP 不是 Kubernetes Workload。
- Hubble 可能把外部来源识别为 `reserved:world` 或 `reserved:remote-node`。
- `source_namespace` 和 `source_workload` 对外部客户端可能为空，或者没有实际分析价值。
- 原始 dashboard 没有 `source_ip` 选择器，因此很难隔离 Splunk、API client、跳板机、Load Balancer 来源等外部客户端。

在本次观察的环境中，Cilium Enterprise 已经配置了包含 `source_ip` 的 Hubble HTTP metrics，但 stock workload dashboard 仍然没有把源 IP 作为一等分析维度暴露出来。

## 解决方案

这个 dashboard 保留原始 dashboard 的 destination workload 视角，但把 source 视角改为 `source_ip`。

dashboard 使用的核心 Prometheus labels 包括：

- `source`
- `source_ip`
- `destination_namespace`
- `destination_workload`
- `method`
- `status`
- `reporter`
- `traffic_direction`

dashboard 默认筛选类似外部来源的 Cilium identities：

- `reserved:world`
- `reserved:remote-node`

这些筛选条件通过 `Source Identity` 变量暴露。如果把 `Source Identity` 改成 `All`，dashboard 也可以显示带有 `source_ip` 的 Workload 来源流量；但它的 panel 命名和聚合方式主要是为 external IP 分析设计的，不是为 workload-to-workload 的可读性优化的。

## 先决条件

### Cilium 和 Hubble

Cilium 必须暴露 Hubble HTTP L7 metrics。关键是 `httpV2` 需要包含 `source_ip` 和 destination workload 相关 labels。

Helm values 示例：

```yaml
hubble:
  metrics:
    enableOpenMetrics: true
    enabled:
      - "httpV2:exemplars=true;labelsContext=source_ip,source_namespace,source_workload,destination_ip,destination_namespace,destination_workload,traffic_direction;sourceContext=workload-name|reserved-identity;destinationContext=workload-name|reserved-identity"
    serviceMonitor:
      enabled: true
```

当前环境启用了更大的 metrics 集合，但这个 dashboard 具体依赖以下 Hubble HTTP V2 metrics：

- `hubble_http_requests_total`
- `hubble_http_request_duration_seconds_sum`
- `hubble_http_request_duration_seconds_count`
- `hubble_http_request_duration_seconds_bucket`

### L7 visibility

只有当 Cilium/Envoy 能看到并解析 HTTP 流量时，Hubble 才能生成 HTTP L7 metrics。常见方式包括 Cilium L7 policy、Ingress/Gateway API 路径，或者显式的 L7 visibility/proxy 配置。

重要限制：

- 明文 HTTP 可以被解析。
- HTTPS passthrough 不能被解析为 HTTP，除非 TLS 在 Cilium/Envoy 可见的位置之前或该位置被终止。
- Streaming response 会在响应完成后才计入 duration metrics；长时间运行的请求可能会较晚才出现在 duration 指标中。

### Prometheus

Prometheus 必须 scrape Cilium/Hubble metrics endpoint。在当前环境中，这是通过启用 Cilium ServiceMonitor 并加上 `release: fsomonitor` label 完成的。

### Grafana dashboard sidecar

提供的 ConfigMap 假设 Grafana sidecar 会监听具有以下 label 和 annotation 的 ConfigMap：

```yaml
labels:
  grafana_dashboard: "1"
annotations:
  grafana_folder: Hubble
```

示例 namespace 是 `fsomonitor`。如果你的 Grafana 部署使用不同的发现规则，请修改 namespace、labels 或 folder annotation。

## 安装方式

### 方式 1：应用提供的 ConfigMap

```bash
kubectl apply -f hubble-l7-http-metrics-external-source-ip-configmap.yaml
```

在当前集群中，这会创建或更新：

```text
ConfigMap: hubble-l7-http-metrics-external-source-ip
Namespace: fsomonitor
Folder: Hubble
Label: grafana_dashboard=1
```

之后 Grafana dashboard sidecar 应该会把 dashboard 文件写入它的 dashboard 目录，Grafana 会自动加载。

### 方式 2：手动导入 JSON

在 Grafana 中直接导入这个文件：

```text
hubble-l7-http-metrics-external-source-ip.json
```

导入时选择 Prometheus datasource。

### 重新生成 dashboard 文件

如果需要修改 panel 布局、变量、labels 或 namespace，更新生成器后运行：

```bash
python3 build_external_source_ip_dashboard.py
```

然后重新应用生成出来的 ConfigMap：

```bash
kubectl apply -f hubble-l7-http-metrics-external-source-ip-configmap.yaml
```

## 验证方式

检查 Hubble HTTP metrics 是否带有 `source_ip`：

```promql
count by (source, source_ip, destination_namespace, destination_workload) (
  hubble_http_requests_total{source_ip!="", destination_namespace="ai-serving"}
)
```

检查 duration metrics 是否也带有 `source_ip`：

```promql
count by (source, source_ip) (
  hubble_http_request_duration_seconds_count{source_ip!="", destination_namespace="ai-serving"}
)
```

检查按 destination workload 聚合的平均 duration：

```promql
sum(rate(hubble_http_request_duration_seconds_sum{source_ip!="", destination_namespace="ai-serving"}[5m]))
by (destination_workload)
/
sum(rate(hubble_http_request_duration_seconds_count{source_ip!="", destination_namespace="ai-serving"}[5m]))
by (destination_workload)
```

## Dashboard 变量

### Prometheus

Grafana datasource 变量。

### Cluster

基于 `hubble_http_requests_total` 中的 `cluster` label 进行过滤。

### Destination Namespace

过滤接收 HTTP 请求的 Kubernetes namespace。生成的 dashboard 默认值是 `ai-serving`。

### Destination Workload

过滤 destination workload。默认值是 `All`。

### Reporter

过滤 Hubble reporter。默认值是 `server`，对于观察进入 destination workload 的请求，通常这是最有用的一侧。

### Source Identity

过滤 Cilium source identity。默认值为：

```text
reserved:world
reserved:remote-node
```

如果你想同时包含 Workload 来源，可以选择 `All`；但这个 dashboard 主要面向 external-source 分析。

### Source IP

按 `source_ip` 过滤。默认值是 `All`。

## Panels

### External Incoming Request Volume

显示在当前 destination namespace/workload、source identity 和 source IP 过滤条件下的总 incoming request rate。

Metric：

```promql
hubble_http_requests_total
```

### External Incoming Success Rate (non-5xx)

显示当前流量中 non-5xx response 占全部 response 的比例。

Metric：

```promql
hubble_http_requests_total
```

### External Incoming Average Duration

显示当前筛选流量的真实平均 request duration。

这个 panel 有意使用：

```promql
hubble_http_request_duration_seconds_sum
/
hubble_http_request_duration_seconds_count
```

它不使用 `histogram_quantile()`，因为当前环境中的 Hubble histogram 最大有限 bucket 是 `10s`。

### Incoming Requests by Source IP and Response Code

按以下维度拆分 request rate：

- `source`
- `source_ip`
- `destination_workload`
- `method`
- `status`

用于识别哪个 external IP 正在访问哪个 workload，以及它收到的 HTTP status code。

### Incoming Success Rate by Source IP

按 external source IP 分组显示 non-5xx success ratio。

### Average Duration by Source IP

按 source IP 分组显示真实平均 duration。

当某个 external client 持续比其他 client 慢时，这个 panel 很有用。

### Average Duration by Source IP and Destination

按 source IP 和 destination workload 分组显示真实平均 duration。

这是回答以下问题的主要 panel：

```text
哪个 external IP 访问哪个 vLLM workload 时最慢？
```

### Requests Over 10s Ratio by Source IP and Destination

显示 duration 超过 Hubble `10s` 有限 histogram bucket 的请求比例。

计算公式：

```promql
(bucket{le="+Inf"} - bucket{le="10.0"}) / bucket{le="+Inf"}
```

这个 panel 是 tail-latency 指示器。它不会估算 10 秒以上的 P95/P99；它只告诉你已完成请求中有多少比例超过了 10 秒。

### Incoming Requests by Destination Workload and Response Code

按 destination workload、HTTP method 和 status code 拆分 request rate。

### Incoming Success Rate by Destination Workload

按 destination workload 分组显示 non-5xx success ratio。

### Average Duration by Destination Workload

按 destination workload 分组显示真实平均 request duration。

它替代了早期的 P50/P95/P99 duration panel，因为 percentile 值会被 `10s` histogram bucket ceiling 截断。

### Requests Over 10s Ratio by Destination Workload

按 destination workload 分组显示超过 10 秒的请求比例。

对于 LLM/vLLM workload，这个 panel 很有用，因为正常请求 duration 可能超过 10 秒，甚至达到分钟级。

## Duration Metric 注意事项

`hubble_http_request_duration_seconds_bucket` 是 Prometheus histogram。在当前观察到的集群中，最大的有限 bucket 是：

```text
le="10.0"
```

下一个 bucket 是：

```text
le="+Inf"
```

当大多数请求都超过 10 秒时，`histogram_quantile()` 无法知道这些请求到底是 11 秒、30 秒还是 2 分钟。它会返回最大的有限 bucket 边界，也就是显示为 `10s`。

因此，这个 dashboard 避免使用 duration percentile panel，改为使用：

- `_sum / _count` 表示真实平均 duration。
- `(+Inf - 10s) / +Inf` 表示超过 10 秒的请求比例。

如果你需要 10 秒以上仍然准确的 P95/P99，请使用带有更宽 bucket 的 application-level metric，或者使用其他能导出适合 LLM serving latency 的 HTTP duration histogram 的 metrics source。

## Source IP 注意事项

`source_ip` label 是 Cilium/Hubble 在 visibility point 看到的 IP。它不一定永远是原始客户端 IP。

常见原因包括：

- Load Balancer source NAT。
- NodePort 或 `externalTrafficPolicy` 行为。
- Reverse proxy。
- 中间 Gateway。
- Node-local routing 导致 Cilium 把来源标记为 `reserved:remote-node`。

例如，一个外部 Splunk client 可能显示为 Splunk IP、Load Balancer IP、Node IP 或其他 NAT 后的地址，具体取决于流量路径。

## 与 Helm Dashboard 的关系

stock `Hubble L7 HTTP Metrics by Workload` dashboard 是在启用 Hubble dashboards 时，由 Cilium/Isovalent Helm chart 安装的。

这个仓库不会替换那个 Helm dashboard。它新增了一个专门面向 external source IP visibility 的 dashboard。

建议两个 dashboard 搭配使用：

- 使用 stock workload dashboard 观察 workload-to-workload 流量。
- 使用这个 dashboard 观察 external-client-to-workload 流量。

## 清理

删除 dashboard ConfigMap：

```bash
kubectl delete configmap hubble-l7-http-metrics-external-source-ip -n fsomonitor
```

ConfigMap 删除后，Grafana sidecar 应该会移除生成出的 dashboard 文件。

