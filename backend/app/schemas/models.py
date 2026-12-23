from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

XY = tuple[float, float]
Bounds = tuple[float, float, float, float]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Point(Model):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Place(Point):
    name: str
    kind: str


class Snap(Model):
    original: Point
    snapped: Point
    node_id: int
    distance_meters: float


class Node(Point):
    node_id: int
    street_count: int
    incoming: int
    outgoing: int


class Line(Model):
    type: Literal["LineString"] = "LineString"
    coordinates: list[XY] = Field(min_length=2)


class EdgeId(Model):
    source: int
    destination: int
    key: int


class Edge(EdgeId):
    monitored:bool|None=None
    osmid: int | list[int] | None
    name: str | None
    highway: str
    oneway: bool
    length_meters: float
    baseline_speed_kmph: float
    speed_source: Literal["maxspeed", "fallback"]
    baseline_travel_time_seconds: float
    access: dict[str, str]
    geometry: Line
    historical_predicted_travel_time_seconds: float | None = None
    incident_delay_seconds: float | None = None
    dynamic_travel_time_seconds: float | None = None
    is_blocked: bool | None = None


class Metadata(Model):
    region: str
    bbox: Bounds
    source: str
    download_date: str
    osm_timestamp: str | None
    extracted_at: str | None = None
    graph_version: str
    node_count: int
    edge_count: int
    max_snap_m: float


class Health(Model):
    status: Literal["ok", "degraded"]
    graph_available: bool
    graph_version: str | None


class Mode(str, Enum):
    distance = "distance"
    fastest = "fastest"


class RouteRequest(Model):
    origin: Point
    destination: Point
    mode: Mode = Mode.distance


class Stats(Model):
    visited_nodes: int
    edge_relaxations: int
    route_nodes: int
    execution_ms: float


class Route(Model):
    route_id: str
    algorithm: Literal["dijkstra"] = "dijkstra"
    mode: Mode
    origin: Snap
    destination: Snap
    node_ids: list[int]
    edges: list[Edge]
    geometry: Line
    distance_meters: float
    estimated_travel_time_seconds: float
    stats: Stats
    graph_version: str


class Step(Model):
    settled: int
    discovered: list[int]
    visited_nodes: int
    edge_relaxations: int


class Trace(Model):
    route: Route
    steps: list[Step]
    positions: dict[int, XY]
    sampled: bool


class Nodes(Model):
    items: list[Node]
    total: int


class Edges(Model):
    items: list[Edge]
    total: int
