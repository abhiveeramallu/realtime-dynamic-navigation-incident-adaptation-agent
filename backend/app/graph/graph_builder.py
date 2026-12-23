import re
import json
from pathlib import Path


import networkx as nx
import osmnx as ox
from shapely.geometry import LineString



SPEEDS = {
    "motorway": 80,
    "trunk": 60,
    "primary": 50,
    "secondary": 40,
    "tertiary": 35,
    "residential": 25,
    "living_street": 15,
    "unclassified": 30,
    "service": 15,
}
ACCESS = (
    "access",
    "vehicle",
    "motor_vehicle",
    "motorcar",
    "emergency",
    "access:conditional",
    "motor_vehicle:conditional",
    "oneway:conditional",
)
FUTURE = (
    "historical_predicted_travel_time_seconds",
    "incident_delay_seconds",
    "dynamic_travel_time_seconds",
    "is_blocked",
)
# graph_from_xml does not run an Overpass filter. Apply OSMnx drive exclusions
# locally, plus explicit motor restrictions and non-static one-way tags.
NON_DRIVE = set(
    """abandoned bridleway bus_guideway busway escape construction corridor cycleway elevator
    escalator footway no path pedestrian planned platform proposed raceway razed rest_area
    service services steps track""".split()
)


def drivable(tags: dict[str, str]) -> bool:
    return bool(tags.get("highway")) and not (
        tags["highway"] in NON_DRIVE
        or tags.get("area") == "yes"
        or tags.get("oneway") in {"reversible", "alternating"}
        or tags.get("service")
        in {"alley", "driveway", "emergency_access", "parking", "parking_aisle", "private"}
        or any(tags.get(tag) in {"no", "private"} for tag in ACCESS[:4])
    )


def speed(tags: dict) -> tuple[float, str]:
    values = tags.get("maxspeed", "")
    limits = []
    for value in values if isinstance(values, list) else [values]:
        for part in str(value).lower().split(";"):
            match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kmh|kph)?\s*", part)
            if match and float(match[1]) > 0:
                limits.append(float(match[1]) * (1.609344 if match[2] == "mph" else 1))
    if limits:
        return min(limits), "maxspeed"
    road = str(tags.get("highway", "road"))
    return (30 if road.endswith("_link") else SPEEDS.get(road, 25)), "fallback"


def enrich(graph: nx.MultiDiGraph) -> None:
    nx.set_node_attributes(graph, ox.stats.count_streets_per_node(graph), "street_count")
    for u, v, data in graph.edges(data=True):
        if "geometry" not in data:
            # Only original, unsimplified two-point OSM segments lack a shape.
            data["geometry"] = LineString(
                [(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in (u, v)]
            )
        kmph, source = speed(data)
        data.update(
            length_meters=data["length"],
            baseline_speed_kmph=kmph,
            speed_source=source,
            baseline_travel_time_seconds=data["length"] * 3.6 / kmph,
        )
        data.update(dict.fromkeys(FUTURE))


def build_network(path: Path, area):
    ox.settings.useful_tags_way=sorted(set(ox.settings.useful_tags_way).union(ACCESS,{'ref','destination','direction'}))
    graph=ox.graph_from_xml(path,simplify=False,retain_all=True,bidirectional=False)
    # Reapply the drive policy to older XML caches too.
    excluded=[(u,v,k) for u,v,k,d in graph.edges(keys=True,data=True) if d.get("highway") in NON_DRIVE]
    graph.remove_edges_from(excluded)
    graph.remove_nodes_from(list(nx.isolates(graph)))
    print("Raw OSMnx graph",graph,flush=True)
    graph=ox.simplification.simplify_graph(graph,edge_attrs_differ=["highway","maxspeed","oneway","ref",*ACCESS],remove_rings=False)
    graph=ox.truncate.truncate_graph_polygon(graph,area)
    graph.remove_nodes_from(list(nx.isolates(graph)))
    enrich(graph)
    print("Simplified",graph,flush=True)
    return graph

def context_for(graph, path: Path):
    data=json.loads(path.read_text())
    places=data['places']
    for node,_,edge in graph.edges(data=True):
        name=edge.get('name')
        if isinstance(name,str) and name not in places:
            d=graph.nodes[node]
            places[name]=dict(name=name,kind='road',lon=d['x'],lat=d['y'])
    return list(places.values()),dict(type='FeatureCollection',features=data['context'])
