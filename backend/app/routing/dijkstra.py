"""Dijkstra over keyed directed arcs. Trace collection is opt-in."""

from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf, isfinite
from time import perf_counter_ns

import networkx as nx

from app.routing.cost_provider import CostProvider, EdgeKey
from app.schemas.models import Stats, Step


@dataclass
class Path:
    edges: list[EdgeKey]
    cost: float
    stats: Stats
    steps: list[Step]
    sampled: bool


def dijkstra(
    graph: nx.MultiDiGraph, start: int, goal: int, weight: CostProvider, trace_limit: int = 0
) -> Path:
    if start not in graph or goal not in graph:
        raise nx.NodeNotFound("Origin or destination is not in the network")
    if trace_limit and trace_limit < 2:
        raise ValueError("Trace limit must be at least two")
    begin = perf_counter_ns()
    queue = [(0.0, start)]
    distance = {start: 0.0}
    previous: dict[int, EdgeKey] = {}
    visited = relaxations = 0
    events: list[tuple[int, int]] = []
    # First discovery is distinct from later improvements in tentative cost.
    discovered_at = {}
    while queue:
        cost, source = heappop(queue)
        if cost != distance[source]:
            continue
        visited += 1
        if source != goal:
            for dest, parallels in graph.adj[source].items():
                for key, data in parallels.items():
                    edge = (source, dest, key)
                    value = weight(edge, data)
                    if value is None:
                        continue
                    if not isfinite(value) or value < 0:
                        raise ValueError("Dijkstra requires finite non-negative weights")
                    candidate = cost + value
                    if candidate < distance.get(dest, inf):
                        if trace_limit and dest not in distance:
                            discovered_at[dest] = visited
                        relaxations += 1
                        distance[dest] = candidate
                        previous[dest] = edge
                        heappush(queue, (candidate, dest))
        if trace_limit:
            events.append((source, relaxations))
        if source == goal:
            break
    else:
        raise nx.NetworkXNoPath("No drivable path between these junctions. Try another selection.")
    edges = []
    cursor = goal
    while cursor != start:
        edge = previous[cursor]
        edges.append(edge)
        cursor = edge[0]
    edges.reverse()
    elapsed = (perf_counter_ns() - begin) / 1e6
    stats = Stats(
        visited_nodes=visited,
        edge_relaxations=relaxations,
        route_nodes=len(edges) + 1,
        execution_ms=elapsed,
    )
    steps = []
    sampled = False
    if trace_limit:
        # Bound both the number of animation frames and the coordinate set.
        indices = list(range(visited))
        if visited > trace_limit:
            indices = [i * (visited - 1) // (trace_limit - 1) for i in range(trace_limit)]
        visible = {events[i][0] for i in indices}
        for node in discovered_at:
            if len(visible) == trace_limit:
                break
            visible.add(node)
        sampled = len(distance) > len(visible)
        discoveries = iter((node, i) for node, i in discovered_at.items() if node in visible)
        pending = next(discoveries, None)
        for i in indices:
            new = []
            while pending and pending[1] <= i + 1:
                new.append(pending[0])
                pending = next(discoveries, None)
            node, count = events[i]
            steps.append(
                Step(settled=node, discovered=new, visited_nodes=i + 1, edge_relaxations=count)
            )
    return Path(edges, distance[goal], stats, steps, sampled)
