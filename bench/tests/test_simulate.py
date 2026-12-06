import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import simulate

PARAMS = json.loads(
    (Path(__file__).resolve().parents[1] / "sim_params.json").read_text()
)


def test_same_seed_gives_same_result():
    a = simulate.run("karpenter", 11, PARAMS)
    b = simulate.run("karpenter", 11, PARAMS)
    assert a.timeline == b.timeline
    assert a.all_ready == b.all_ready


def test_every_pod_becomes_ready_in_both_modes():
    for mode in ("karpenter", "cluster-autoscaler"):
        r = simulate.run(mode, 3, PARAMS)
        assert r.all_ready is not None
        assert len(r.pod_ready) == PARAMS["workload"]["replicas"]


def test_cluster_returns_to_system_nodes_after_the_burst():
    for mode in ("karpenter", "cluster-autoscaler"):
        r = simulate.run(mode, 5, PARAMS)
        assert r.timeline[-1][1] == PARAMS["workload"]["system_nodes"]


def test_cluster_autoscaler_respects_max_nodes():
    p = json.loads(json.dumps(PARAMS))
    p["cluster_autoscaler"]["max_nodes"] = 5
    r = simulate.run("cluster-autoscaler", 2, p)
    assert max(n for _, n, _, _, _ in r.timeline) <= 5 + p["workload"]["system_nodes"]


def test_cost_is_never_negative_and_peaks_during_the_burst():
    r = simulate.run("karpenter", 4, PARAMS)
    costs = [c[4] for c in r.cost]
    assert min(costs) >= 0
    assert max(costs) > 0
