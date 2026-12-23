from typing import Protocol

import networkx as nx
import osmnx as ox
from shapely.geometry import box

from app.schemas.models import Bounds, Node, Point, Snap


class Snapper(Protocol):
    def snap(self, point: Point) -> Snap: ...


class SpatialIndex:
    def __init__(self, graph: nx.MultiDiGraph, max_snap_m: float):
        self.graph = graph
        self.max_snap_m = max_snap_m
        self.nodes, self.edges = ox.graph_to_gdfs(graph)
        # Construct both GeoPandas spatial indices at startup.
        self.node_index = self.nodes.sindex
        self.edge_index = self.edges.sindex

    def snap(self, point: Point) -> Snap:
        node, distance = ox.distance.nearest_nodes(
            self.graph, point.lon, point.lat, return_dist=True
        )
        if distance > self.max_snap_m:
            raise ValueError(
                f"Nearest junction is {distance:,.0f} m away. Choose a point within "
                f"{self.max_snap_m:g} m of the network."
            )
        attrs = self.graph.nodes[node]
        return Snap(
            original=point,
            snapped=Point(lat=attrs["y"], lon=attrs["x"]),
            node_id=node,
            distance_meters=distance,
        )

    def node(self, node_id: int) -> Node:
        d = self.graph.nodes[node_id]
        return Node(
            node_id=node_id,
            lat=d["y"],
            lon=d["x"],
            street_count=d["street_count"],
            incoming=self.graph.in_degree(node_id),
            outgoing=self.graph.out_degree(node_id),
        )

    def query(self, bbox: Bounds, edges: bool, limit: int):
        frame = self.edges if edges else self.nodes
        index = self.edge_index if edges else self.node_index
        matches = index.query(box(*bbox), predicate="intersects", sort=True)
        return frame.index.take(matches[:limit]).tolist(), len(matches)
