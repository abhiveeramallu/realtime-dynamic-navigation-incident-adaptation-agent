import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

import networkx as nx
import osmnx as ox
from shapely.geometry import LineString, Polygon, box, mapping

from app.config import Settings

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
    """abandoned bridleway bus_guideway construction corridor cycleway elevator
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


def tags(element):
    return {tag.attrib["k"]: tag.attrib["v"] for tag in element.findall("tag")}


def build_network(path: Path, settings: Settings):
    root = ET.parse(path).getroot()
    area = box(*settings.bbox)
    nodes = {x.attrib["id"]: x for x in root.findall("node")}
    coords = {i: (float(n.attrib["lon"]), float(n.attrib["lat"])) for i, n in nodes.items()}
    drive = ET.Element("osm", version="0.6")
    used = set()
    context = []
    places = {}

    def add_place(t, xy, kind):
        name = t.get("name:en") or t.get("name")
        lon, lat = xy
        w, s, e, n = settings.bbox
        if name and kind and w <= lon <= e and s <= lat <= n:
            places.setdefault(name, dict(name=name, kind=kind, lon=lon, lat=lat))

    def place_kind(t):
        return t.get("place") or t.get("amenity") or t.get("historic") or t.get("railway")

    for i, node in nodes.items():
        t = tags(node)
        add_place(t, coords[i], place_kind(t))

    for way in root.findall("way"):
        t = tags(way)
        refs = [nd.attrib["ref"] for nd in way.findall("nd")]
        if len(refs) < 2:
            continue
        if drivable(t):
            drive.append(way)
            used.update(refs)
        line = LineString([coords[i] for i in refs])
        geom = Polygon(line) if line.is_ring and not t.get("highway") else line
        if not geom.intersects(area):
            continue
        if not t.get("highway") and t.get("railway") != "rail":
            add_place(t, geom.representative_point().coords[0], place_kind(t))
        kind = (
            t.get("highway")
            or t.get("natural")
            or t.get("waterway")
            or t.get("railway")
            or t.get("leisure")
            or t.get("landuse")
            or place_kind(t)
        )
        if kind:
            context.append(
                dict(
                    type="Feature",
                    geometry=mapping(geom),
                    properties={
                        "kind": kind,
                        "name": t.get("name:en") or t.get("name"),
                        "ref": t.get("ref"),
                    },
                )
            )

    drive.extend(n for i, n in nodes.items() if i in used)
    ox.settings.useful_tags_way = sorted(set(ox.settings.useful_tags_way).union(ACCESS))
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "drive.osm"
        ET.ElementTree(drive).write(xml, encoding="utf-8")
        graph = ox.graph_from_xml(xml, simplify=False, retain_all=True, bidirectional=False)
    graph = ox.simplification.simplify_graph(
        graph, edge_attrs_differ=["highway", "maxspeed", "oneway", *ACCESS], remove_rings=False
    )
    graph = ox.truncate.truncate_graph_polygon(graph, area)
    graph.remove_nodes_from(list(nx.isolates(graph)))
    enrich(graph)
    for _, _, data in graph.edges(data=True):
        names = data.get("name", [])
        for name in names if isinstance(names, list) else [names]:
            add_place({"name": name}, data["geometry"].coords[0], "road")
    return (
        graph,
        list(places.values()),
        dict(type="FeatureCollection", features=context),
        root.find("meta").get("osm_base") if root.find("meta") is not None else None,
    )
