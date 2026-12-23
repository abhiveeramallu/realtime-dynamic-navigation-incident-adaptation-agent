from math import isclose, isfinite

import networkx as nx
from shapely.geometry import LineString


def validate(graph: nx.MultiDiGraph) -> None:
    if not isinstance(graph, nx.MultiDiGraph) or not graph.number_of_edges():
        raise ValueError("A nonempty directed multigraph is required")
    for node, attrs in graph.nodes(data=True):
        if not (
            isinstance(node, int)
            and -90 <= attrs.get("y", 999) <= 90
            and -180 <= attrs.get("x", 999) <= 180
            and attrs.get("street_count", -1) >= 0
        ):
            raise ValueError(f"Invalid node {node}")
    for u, v, key, d in graph.edges(keys=True, data=True):
        label = f"{u}/{v}/{key}"
        if d.get("speed_source") not in ("fallback", "maxspeed"):
            raise ValueError(f"Missing speed provenance at {label}")
        if not isinstance(key, int) or not isinstance(d.get("oneway"), bool):
            raise ValueError(f"Invalid key or direction at {label}")
        for name in ("length_meters", "baseline_speed_kmph", "baseline_travel_time_seconds"):
            val = d.get(name)
            if not isinstance(val, (float, int)) or not isfinite(val) or val <= 0:
                raise ValueError(f"Invalid {name} at {label}")
        if d.get("length") != d["length_meters"] or not isclose(
            d["baseline_travel_time_seconds"], d["length_meters"] * 3.6 / d["baseline_speed_kmph"]
        ):
            raise ValueError(f"Inconsistent costs at {label}")
        line = d.get("geometry")
        if not isinstance(line, LineString) or not line.is_valid:
            raise ValueError(f"Invalid geometry at {label}")
        for node, end in ((u, 0), (v, -1)):
            if line.coords[end] != (graph.nodes[node]["x"], graph.nodes[node]["y"]):
                raise ValueError(f"Discontinuous geometry at {label}")
