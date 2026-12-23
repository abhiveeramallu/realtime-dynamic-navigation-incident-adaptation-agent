import networkx as nx

from app.routing.cost_provider import Baseline, EdgeKey
from app.schemas.models import Mode


def reference(
    graph: nx.MultiDiGraph, start: int, goal: int, mode: Mode
) -> tuple[float, list[EdgeKey]]:
    attribute = Baseline(mode).attribute
    cost, nodes = nx.single_source_dijkstra(graph, start, target=goal, weight=attribute)
    edges = [
        (u, v, min(graph[u][v], key=lambda k: graph[u][v][k][attribute]))
        for u, v in zip(nodes, nodes[1:])
    ]
    return cost, edges
