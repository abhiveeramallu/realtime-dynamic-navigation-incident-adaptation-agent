from typing import Literal
from app.schemas.models import Line,Model

class DatasetMeta(Model):
    dataset:str
    sensors:int
    timestamps:int
    start:str
    end:str
    interval_minutes:int
    units:str
    kmh_per_mph:float
    timezone:str
    source_clock:str

class Validation(DatasetMeta):
    nonexistent_rows:int
    duplicates:int
    chronological:bool
    nulls:int
    zero_speeds:int
    invalid_speeds:int
    missing:int
    observed:int
    missing_fraction:float
    all_missing_rows:int
    minimum_observed_mph:float
    maximum_mph:float
    adjacency_shape:tuple[int,int]
    order_verified:bool
    weighted_relationships:int
    coordinates_valid:bool
    unique_locations:int

class Coverage(Model):
    graph_version:str
    sensors:int
    matched:int
    ambiguous:int
    unresolved:int
    verified_directions:int
    monitored_edges:int
    unmonitored_edges:int
    total_edges:int
    monitored_length_m:float
    total_length_m:float
    edge_percent:float
    length_percent:float
    note:str

class Sensor(Model):
    sensor_id:str
    latitude:float
    longitude:float
    status:Literal['matched','ambiguous','unresolved']
    confidence:float
    direction_status:Literal['unverified']
    name:str
    highway:str
    ref:str
    distance_m:float|None
    road_lat:float|None
    road_lon:float|None
    source:int|None
    destination:int|None
    key:int|None
    osmid:str
    graph_version:str
    candidates:int
    margin:float|None
    neighbor_support:float|None
    geometry:Line|None=None

class SensorList(Model):
    items:list[Sensor]
    total:int
    offset:int

class MappingDetail(Model):
    candidate:Sensor
    accepted:bool
    reason:str

class FileSource(Model):
    url:str
    bytes:int
    sha256:str
    downloaded_at:str
    upstream_id:str

class DatasetInfo(DatasetMeta):
    files:dict[str,FileSource]

class Observation(Model):
    local_time: str
    timestamp: str | None
    mph: float | None
    kmh: float | None
    missing: bool
    clock_gap: bool

class Weekday(Model):
    weekday: str
    observed: int
    mean_mph: float | None

class History(Model):
    sensor_id: str
    day: str
    timezone: str
    missing: int
    samples: list[Observation]
    weekly: list[Weekday]
