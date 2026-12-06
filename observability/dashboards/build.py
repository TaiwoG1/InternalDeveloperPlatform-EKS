"""Generate the Grafana dashboards shipped with the platform.

The JSON files are written to gitops/charts/dashboards/dashboards. Keeping the
panels in code makes a change to a query a one line diff instead of a rewrite of
a large exported file.
"""

import json
from pathlib import Path

OUT = (
    Path(__file__).resolve().parents[2]
    / "gitops"
    / "charts"
    / "dashboards"
    / "dashboards"
)
DS = {"type": "prometheus", "uid": "prometheus"}


def target(expr, legend="", ref="A"):
    return {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": ref}


class Board:
    def __init__(self, uid, title, tags, variables=None):
        self.uid = uid
        self.title = title
        self.tags = tags
        self.variables = variables or []
        self.panels = []
        self._id = 0
        self._x = 0
        self._y = 0

    def _place(self, width, height):
        if self._x + width > 24:
            self._x = 0
            self._y += height
        pos = {"x": self._x, "y": self._y, "w": width, "h": height}
        self._x += width
        return pos

    def row(self, title):
        self._x = 0
        self._y += 8
        self._id += 1
        self.panels.append(
            {
                "id": self._id,
                "type": "row",
                "title": title,
                "collapsed": False,
                "gridPos": {"x": 0, "y": self._y, "w": 24, "h": 1},
            }
        )
        self._y += 1

    def stat(self, title, expr, unit="short", width=6, thresholds=None):
        self._id += 1
        steps = thresholds or [{"color": "green", "value": None}]
        self.panels.append(
            {
                "id": self._id,
                "type": "stat",
                "title": title,
                "datasource": DS,
                "gridPos": self._place(width, 4),
                "targets": [target(expr)],
                "fieldConfig": {
                    "defaults": {
                        "unit": unit,
                        "thresholds": {"mode": "absolute", "steps": steps},
                    },
                    "overrides": [],
                },
                "options": {
                    "reduceOptions": {"calcs": ["lastNotNull"]},
                    "colorMode": "value",
                },
            }
        )

    def series(self, title, queries, unit="short", width=12, height=8, stack=False):
        self._id += 1
        custom = {
            "lineWidth": 2,
            "fillOpacity": 10 if not stack else 40,
            "showPoints": "never",
        }
        if stack:
            custom["stacking"] = {"mode": "normal"}
        self.panels.append(
            {
                "id": self._id,
                "type": "timeseries",
                "title": title,
                "datasource": DS,
                "gridPos": self._place(width, height),
                "targets": [
                    target(expr, legend, chr(ord("A") + i))
                    for i, (expr, legend) in enumerate(queries)
                ],
                "fieldConfig": {
                    "defaults": {"unit": unit, "custom": custom},
                    "overrides": [],
                },
                "options": {
                    "legend": {
                        "displayMode": "table",
                        "placement": "bottom",
                        "calcs": ["mean", "max"],
                    },
                    "tooltip": {"mode": "multi"},
                },
            }
        )

    def render(self):
        return {
            "uid": self.uid,
            "title": self.title,
            "tags": self.tags,
            "timezone": "browser",
            "schemaVersion": 39,
            "version": 1,
            "refresh": "30s",
            "time": {"from": "now-6h", "to": "now"},
            "templating": {"list": self.variables},
            "panels": self.panels,
            "editable": True,
        }


def query_var(name, query, multi=True, include_all=True):
    return {
        "name": name,
        "type": "query",
        "datasource": DS,
        "query": {"query": query, "refId": f"var-{name}"},
        "definition": query,
        "refresh": 2,
        "multi": multi,
        "includeAll": include_all,
        "current": {"selected": True, "text": "All", "value": "$__all"},
        "sort": 1,
    }


def platform_overview():
    b = Board(
        "lp-platform",
        "Launchpad / Platform overview",
        ["launchpad", "platform"],
        [query_var("cluster", "label_values(kube_node_info, cluster)")],
    )
    sel = 'cluster=~"$cluster"'
    b.stat("Nodes", f"count(kube_node_info{{{sel}}})")
    b.stat("Running pods", f'sum(kube_pod_status_phase{{{sel},phase="Running"}})')
    b.stat(
        "Pending pods",
        f'sum(kube_pod_status_phase{{{sel},phase="Pending"}})',
        thresholds=[
            {"color": "green", "value": None},
            {"color": "orange", "value": 1},
            {"color": "red", "value": 10},
        ],
    )
    b.stat(
        "Not ready nodes",
        f'count(kube_node_status_condition{{{sel},condition="Ready",status="true"}} == 0) or vector(0)',
        thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}],
    )
    b.series(
        "Nodes by cluster",
        [(f"count by (cluster) (kube_node_info{{{sel}}})", "{{cluster}}")],
    )
    b.series(
        "Pods by phase",
        [(f"sum by (phase) (kube_pod_status_phase{{{sel}}})", "{{phase}}")],
        stack=True,
    )
    b.series(
        "CPU requested vs allocatable (cores)",
        [
            (
                f'sum by (cluster) (kube_pod_container_resource_requests{{{sel},resource="cpu"}})',
                "requested {{cluster}}",
            ),
            (
                f'sum by (cluster) (kube_node_status_allocatable{{{sel},resource="cpu"}})',
                "allocatable {{cluster}}",
            ),
        ],
    )
    b.series(
        "Memory requested vs allocatable",
        [
            (
                f'sum by (cluster) (kube_pod_container_resource_requests{{{sel},resource="memory"}})',
                "requested {{cluster}}",
            ),
            (
                f'sum by (cluster) (kube_node_status_allocatable{{{sel},resource="memory"}})',
                "allocatable {{cluster}}",
            ),
        ],
        unit="bytes",
    )
    b.row("Remote write")
    b.series(
        "Samples sent per second",
        [
            (
                "sum by (cluster) (rate(prometheus_remote_storage_samples_total[5m]))",
                "{{cluster}}",
            )
        ],
        unit="ops",
    )
    b.series(
        "Samples failed per second",
        [
            (
                "sum by (cluster) (rate(prometheus_remote_storage_samples_failed_total[5m]))",
                "{{cluster}}",
            )
        ],
        unit="ops",
    )
    return b


def service_red():
    b = Board(
        "lp-service-red",
        "Launchpad / Service rate, errors, duration",
        ["launchpad", "service"],
        [
            query_var(
                "cluster",
                "label_values(http_requests_total, cluster)",
                multi=False,
                include_all=False,
            ),
            query_var(
                "namespace",
                'label_values(http_requests_total{cluster="$cluster"}, namespace)',
                multi=False,
                include_all=False,
            ),
            query_var(
                "service",
                'label_values(http_requests_total{cluster="$cluster",namespace="$namespace"}, service)',
                multi=False,
                include_all=False,
            ),
        ],
    )
    sel = 'cluster="$cluster",namespace="$namespace",service="$service"'
    b.stat("Request rate", f"sum(rate(http_requests_total{{{sel}}}[5m]))", unit="reqps")
    b.stat(
        "Error ratio",
        f'sum(rate(http_requests_total{{{sel},status=~"5.."}}[5m])) / clamp_min(sum(rate(http_requests_total{{{sel}}}[5m])), 1e-9)',
        unit="percentunit",
        thresholds=[
            {"color": "green", "value": None},
            {"color": "orange", "value": 0.005},
            {"color": "red", "value": 0.02},
        ],
    )
    b.stat(
        "p95 latency",
        f"histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{{sel}}}[5m])))",
        unit="s",
    )
    b.stat(
        "Ready replicas",
        'sum(kube_deployment_status_replicas_ready{cluster="$cluster",namespace="$namespace",deployment="$service"})',
    )
    b.series(
        "Requests per second by status",
        [(f"sum by (status) (rate(http_requests_total{{{sel}}}[1m]))", "{{status}}")],
        unit="reqps",
        stack=True,
    )
    b.series(
        "Latency quantiles",
        [
            (
                f"histogram_quantile({q}, sum by (le) (rate(http_request_duration_seconds_bucket{{{sel}}}[1m])))",
                f"p{int(q * 100)}",
            )
            for q in (0.5, 0.95, 0.99)
        ],
        unit="s",
    )
    b.series(
        "Replicas",
        [
            (
                'kube_horizontalpodautoscaler_status_current_replicas{cluster="$cluster",namespace="$namespace",horizontalpodautoscaler="$service"}',
                "current",
            ),
            (
                'kube_horizontalpodautoscaler_status_desired_replicas{cluster="$cluster",namespace="$namespace",horizontalpodautoscaler="$service"}',
                "desired",
            ),
            (
                'kube_horizontalpodautoscaler_spec_max_replicas{cluster="$cluster",namespace="$namespace",horizontalpodautoscaler="$service"}',
                "max",
            ),
        ],
    )
    b.series(
        "CPU usage vs request (cores)",
        [
            (
                'sum(rate(container_cpu_usage_seconds_total{cluster="$cluster",namespace="$namespace",pod=~"$service-.*",container!=""}[1m]))',
                "usage",
            ),
            (
                'sum(kube_pod_container_resource_requests{cluster="$cluster",namespace="$namespace",pod=~"$service-.*",resource="cpu"})',
                "requested",
            ),
        ],
    )
    b.series(
        "Error budget burn (multiple of allowed rate)",
        [
            (
                'launchpad:http_error_ratio:rate5m{namespace="$namespace",service="$service",cluster="$cluster"} / (1 - 0.995)',
                "5m",
            ),
            (
                'launchpad:http_error_ratio:rate1h{namespace="$namespace",service="$service",cluster="$cluster"} / (1 - 0.995)',
                "1h",
            ),
            (
                'launchpad:http_error_ratio:rate6h{namespace="$namespace",service="$service",cluster="$cluster"} / (1 - 0.995)',
                "6h",
            ),
        ],
    )
    return b


def scaling():
    b = Board(
        "lp-scaling",
        "Launchpad / Node scaling",
        ["launchpad", "scaling"],
        [query_var("cluster", "label_values(kube_node_info, cluster)")],
    )
    sel = 'cluster=~"$cluster"'
    b.stat("Nodes", f"count(kube_node_info{{{sel}}})")
    b.stat("Pending pods", f'sum(kube_pod_status_phase{{{sel},phase="Pending"}})')
    b.stat(
        "Spot nodes",
        f'count(kube_node_labels{{{sel},label_karpenter_sh_capacity_type="spot"}}) or vector(0)',
    )
    b.stat(
        "On demand nodes",
        f'count(kube_node_labels{{{sel},label_karpenter_sh_capacity_type="on-demand"}}) or vector(0)',
    )
    b.series(
        "Pod startup duration, p50 and p95",
        [
            (
                f"histogram_quantile(0.5, sum by (le) (rate(karpenter_pods_startup_duration_seconds_bucket{{{sel}}}[5m])))",
                "p50",
            ),
            (
                f"histogram_quantile(0.95, sum by (le) (rate(karpenter_pods_startup_duration_seconds_bucket{{{sel}}}[5m])))",
                "p95",
            ),
        ],
        unit="s",
    )
    b.series(
        "Node claims created and terminated",
        [
            (
                f"sum(increase(karpenter_nodeclaims_created_total{{{sel}}}[5m]))",
                "created",
            ),
            (
                f"sum(increase(karpenter_nodeclaims_terminated_total{{{sel}}}[5m]))",
                "terminated",
            ),
        ],
    )
    b.series(
        "Nodes by capacity type",
        [
            (
                f"count by (label_karpenter_sh_capacity_type) (kube_node_labels{{{sel}}})",
                "{{label_karpenter_sh_capacity_type}}",
            )
        ],
        stack=True,
    )
    b.series(
        "Nodes by instance type",
        [
            (
                f"count by (label_node_kubernetes_io_instance_type) (kube_node_labels{{{sel}}})",
                "{{label_node_kubernetes_io_instance_type}}",
            )
        ],
        stack=True,
    )
    b.series(
        "Allocatable CPU against requested CPU",
        [
            (
                f'sum(kube_node_status_allocatable{{{sel},resource="cpu"}})',
                "allocatable",
            ),
            (
                f'sum(kube_pod_container_resource_requests{{{sel},resource="cpu"}})',
                "requested",
            ),
        ],
    )
    return b


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for board in (platform_overview(), service_red(), scaling()):
        path = OUT / f"{board.uid}.json"
        path.write_text(json.dumps(board.render(), indent=2) + "\n")
        print("wrote", path.relative_to(OUT.parents[3]))


if __name__ == "__main__":
    main()
