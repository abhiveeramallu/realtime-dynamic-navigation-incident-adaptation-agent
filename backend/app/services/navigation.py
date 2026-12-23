from uuid import uuid4

from app.graph.graph_loader import Snapshot
from app.graph.spatial_index import Snapper, SpatialIndex
from app.routing.cost_provider import Baseline
from app.routing.dijkstra import dijkstra
from app.routing.route_geometry import describe, route_geometry
from app.schemas.models import Route, RouteRequest, Trace


class Navigation:
    def __init__(self, snapshot: Snapshot, max_snap_m: float, snapper: Snapper | None = None):
        self.monitored: set[tuple[int,int,int]]|None=None
        self.snapshot = snapshot
        self.graph = snapshot.graph
        self.index = SpatialIndex(self.graph, max_snap_m)
        self.snapper = snapper or self.index
        self.metadata = snapshot.metadata.model_copy(update={"max_snap_m": max_snap_m})

    def edge(self,key):
        result=describe(self.graph,key)
        if self.monitored is not None:
            result.monitored=key in self.monitored
        return result

    def calculate(self, request: RouteRequest, trace_limit: int = 0) -> Route | Trace:
        origin = self.snapper.snap(request.origin)
        destination = self.snapper.snap(request.destination)
        path = dijkstra(
            self.graph, origin.node_id, destination.node_id, Baseline(request.mode), trace_limit
        )
        edges = [self.edge(edge) for edge in path.edges]
        route = Route(
            route_id=uuid4().hex,
            mode=request.mode,
            origin=origin,
            destination=destination,
            node_ids=[origin.node_id, *(e.destination for e in edges)],
            edges=edges,
            geometry=route_geometry(self.graph, origin.node_id, edges),
            distance_meters=sum(e.length_meters for e in edges),
            estimated_travel_time_seconds=sum(e.baseline_travel_time_seconds for e in edges),
            stats=path.stats,
            graph_version=self.metadata.graph_version,
        )
        if not trace_limit:
            return route
        ids = {node for step in path.steps for node in (step.settled, *step.discovered)}
        nodes = self.graph.nodes
        return Trace(
            route=route,
            steps=path.steps,
            sampled=path.sampled,
            positions={n: (nodes[n]["x"], nodes[n]["y"]) for n in ids},
        )
