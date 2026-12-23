import networkx as nx
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import LineString

from app.config import Settings
from app.graph.graph_builder import enrich
from app.graph.graph_loader import GraphMLStore, Snapshot
from app.main import create_app
from app.schemas.models import Metadata


@pytest.fixture
def graph():
    # Deliberately small, deterministic test-only topology. Never served by the app.
    g = nx.MultiDiGraph(crs="epsg:4326")
    for i in range(1, 6):
        g.add_node(i, x=79 + i / 1000, y=13.0)
    for u, v, k, length, limit in [
        (1, 2, 0, 180, "60"),
        (1, 2, 7, 120, "20"),
        (2, 3, 0, 110, None),
        (1, 3, 0, 300, "40"),
        (4, 5, 0, 110, None),
    ]:
        g.add_edge(
            u, v, key=k, length=length, oneway=True, highway="residential", osmid=u * 100 + v
        )
        if limit:
            g[u][v][k]["maxspeed"] = limit
    g[1][2][7]["geometry"] = LineString([(79.001, 13), (79.0015, 13.0002), (79.002, 13)])
    enrich(g)
    return g


@pytest.fixture
def storage(graph, tmp_path):
    meta = Metadata(
        region="test",
        bbox=(79, 12, 80, 14),
        source="fixture",
        download_date="test",
        osm_timestamp=None,
        graph_version="test",
        node_count=5,
        edge_count=5,
        max_snap_m=400,
    )
    store = GraphMLStore(tmp_path)
    store.save(Snapshot(graph, meta, [], {"type": "FeatureCollection", "features": []}))
    return store


@pytest.fixture
def client(storage):
    with TestClient(create_app(Settings(trace_limit=2), storage)) as c:
        yield c
