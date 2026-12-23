from typing import Annotated

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response


from app.schemas.models import (
    Bounds,
    Edge,
    Edges,
    Health,
    Metadata,
    Node,
    Nodes,
    Place,
    Point,
    Route,
    RouteRequest,
    Snap,
    Trace,
)
from app.services.navigation import Navigation

router = APIRouter(prefix="/api/v1")


def service(request: Request) -> Navigation:
    nav = request.app.state.navigation
    if nav is None:
        raise HTTPException(
            503, "Road network unavailable. Prepare the graph and restart the backend."
        )
    return nav


def boundary(bbox: Annotated[str, Query(description="west,south,east,north")]) -> Bounds:
    try:
        w, s, e, n = map(float, bbox.split(","))
        if -180 <= w < e <= 180 and -90 <= s < n <= 90:
            return w, s, e, n
    except ValueError:
        pass
    raise HTTPException(422, "Expected bbox west,south,east,north in geographic degrees")


Nav = Annotated[Navigation, Depends(service)]
Viewport = Annotated[Bounds, Depends(boundary)]
Limit = Annotated[int, Query(ge=1, le=5000)]


@router.get("/health")
def health(request: Request) -> Health:
    nav = request.app.state.navigation
    return Health(
        status="ok" if nav else "degraded",
        graph_available=nav is not None,
        graph_version=nav.metadata.graph_version if nav else None,
    )


@router.get("/network/metadata")
def metadata(nav: Nav) -> Metadata:
    return nav.metadata


@router.get("/network/places")
def places(nav: Nav, q: str = "") -> list[Place]:
    return [place for place in nav.snapshot.places if q.casefold() in place.name.casefold()]


@router.get("/network/map.geojson")
def basemap(nav: Nav, request: Request, bbox:str|None=None, zoom: int=Query(10,ge=0,le=20)) -> Response:
    region = boundary(bbox) if bbox else nav.metadata.bbox
    etag = f'"{nav.metadata.graph_version}-{zoom}-{",".join(map(str,region))}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304)
    return Response(
        request.app.state.basemap.render(region,zoom),
        media_type="application/geo+json",
        headers={"ETag": etag, "Cache-Control": "no-cache"},
    )


@router.get("/network/nodes")
def nodes(nav: Nav, bbox: Viewport, limit: Limit = 2000) -> Nodes:
    ids, total = nav.index.query(bbox, False, limit)
    return Nodes(items=[nav.index.node(i) for i in ids], total=total)


@router.get("/network/edges")
def edges(nav: Nav, bbox: Viewport, limit: Limit = 2500) -> Edges:
    ids, total = nav.index.query(bbox, True, limit)
    return Edges(items=[nav.edge(edge) for edge in ids], total=total)


@router.get("/network/nodes/{node_id}")
def node(node_id: int, nav: Nav) -> Node:
    if node_id not in nav.graph:
        raise HTTPException(404, "Junction not in this network")
    return nav.index.node(node_id)


@router.get("/network/edges/{source}/{destination}/{key}")
def edge(source: int, destination: int, key: int, nav: Nav) -> Edge:
    if not nav.graph.has_edge(source, destination, key):
        raise HTTPException(404, "Directed edge not in this network")
    return nav.edge((source, destination, key))


@router.post("/network/snap")
def snap(point: Point, nav: Nav) -> Snap:
    try:
        return nav.snapper.snap(point)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def compute(body: RouteRequest, nav: Navigation, trace_limit: int = 0):
    try:
        return nav.calculate(body, trace_limit)
    except nx.NetworkXNoPath as exc:
        raise HTTPException(409, str(exc)) from exc
    except (nx.NodeNotFound, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/routes/calculate")
def calculate(body: RouteRequest, nav: Nav) -> Route:
    return compute(body, nav)


@router.post("/routes/trace")
def trace(body: RouteRequest, nav: Nav, request: Request) -> Trace:
    return compute(body, nav, request.app.state.settings.trace_limit)
