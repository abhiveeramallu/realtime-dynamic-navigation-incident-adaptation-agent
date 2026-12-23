import networkx as nx
import pytest

from app.routing.cost_provider import Baseline
from app.routing.dijkstra import dijkstra
from app.routing.networkx_router import reference
from app.schemas.models import Mode


@pytest.mark.parametrize("mode,key", [(Mode.distance, 7), (Mode.fastest, 0)])
def test_parallel_and_reference(graph, mode, key):
    p = dijkstra(graph, 1, 3, Baseline(mode))
    assert p.edges == [(1, 2, key), (2, 3, 0)]
    assert p.cost == pytest.approx(reference(graph, 1, 3, mode)[0])
    assert not p.steps
    assert dijkstra(graph, 1, 1, Baseline(mode)).edges == []


def test_unreachable(graph):
    for a, b in [(3, 1), (2, 4)]:
        with pytest.raises(nx.NetworkXNoPath):
            dijkstra(graph, a, b, Baseline(Mode.distance))
    with pytest.raises(nx.NodeNotFound):
        dijkstra(graph, 1, 999, Baseline(Mode.distance))


def test_custom_costs(graph):
    assert dijkstra(graph, 1, 3, lambda edge, data: 0).cost == 0
    with pytest.raises(ValueError):
        dijkstra(graph, 1, 3, lambda edge, data: -1)
    assert dijkstra(graph, 1, 3, lambda e, d: None if e[1] == 2 else 1).edges == [(1, 3, 0)]


def test_equal_cost_alternatives_and_full_trace(graph):
    graph[1][3][0]["length_meters"] = 230
    result = dijkstra(graph, 1, 3, Baseline(Mode.distance), 10)
    assert result.cost == reference(graph, 1, 3, Mode.distance)[0] == 230
    assert not result.sampled
    assert result.steps[0].discovered == [2, 3]
    assert result.steps[-1].settled == 3
    assert result.steps[-1].edge_relaxations == result.stats.edge_relaxations
