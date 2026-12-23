import networkx as nx

from app.graph.graph_builder import ACCESS
from app.routing.cost_provider import EdgeKey
from app.schemas.models import Edge, Line


def display(value) -> str:
    return " / ".join(map(str, value)) if isinstance(value, list) else str(value)


def describe(graph: nx.MultiDiGraph, edge: EdgeKey) -> Edge:
    u, v, key = edge
    d = graph.edges[edge]
    return Edge(
        source=u,
        destination=v,
        key=key,
        name=display(d["name"]) if d.get("name") else None,
        highway=display(d.get("highway", "road")),
        osmid=d.get("osmid"),
        oneway=d["oneway"],
        length_meters=d["length_meters"],
        baseline_speed_kmph=d["baseline_speed_kmph"],
        baseline_travel_time_seconds=d["baseline_travel_time_seconds"],
        speed_source=d["speed_source"],
        access={a: display(d[a]) for a in ACCESS if a in d},
        geometry=Line(coordinates=list(d["geometry"].coords)),
    )


def route_geometry(graph: nx.MultiDiGraph, start: int, edges: list[Edge]) -> Line:
    node = graph.nodes[start]
    coords = [(node["x"], node["y"])]
    for edge in edges:
        if coords[-1] != edge.geometry.coordinates[0]:
            raise ValueError("Road geometry is discontinuous")
        coords.extend(edge.geometry.coordinates[1:])
    # A valid GeoJSON LineString requires at least two positions, even at rest.
    return Line(coordinates=coords if edges else coords * 2)
