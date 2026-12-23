import osmnx as ox
import pytest
from fastapi.testclient import TestClient

from app.config import ROOT, Settings
from app.main import create_app
from app.routing.networkx_router import reference
from app.schemas.models import Mode


def test_snapshot_integration():
    with TestClient(
        create_app(Settings(graph_dir=ROOT / "data/graph", max_snap_m=400, trace_limit=1500))
    ) as client:
        nav = client.app.state.navigation
        graph = nav.graph
        assert graph.graph["simplified"] and len(graph) > 100
        assert any(k > 0 for u, v, k in graph.edges(keys=True))
        assert any(d["oneway"] and not graph.has_edge(v, u) for u, v, d in graph.edges(data=True))
        places = {p.name: p.model_dump(include={"lat", "lon"}) for p in nav.snapshot.places}
        for _, _, edge in graph.edges(data=True):
            points = list(edge["geometry"].coords)
            polyline = sum(
                ox.distance.great_circle(y, x, b, a) for (x, y), (a, b) in zip(points, points[1:])
            )
            assert polyline == pytest.approx(edge["length"], rel=1e-6)
        for origin, destination in [
            ("Gandhi Nagar", "Christian Medical College Hospital"),
            ("Shivam Hospital", "Vellore Fort"),
        ]:
            for mode in Mode:
                body = dict(
                    origin=places[origin],
                    destination=places[destination],
                    mode=mode,
                )
                result = client.post("/api/v1/routes/calculate", json=body).json()
                nodes = result["node_ids"]
                expected, _ = reference(graph, nodes[0], nodes[-1], mode)
                value = (
                    "distance_meters" if mode == Mode.distance else "estimated_travel_time_seconds"
                )
                assert result[value] == pytest.approx(expected)
                edges = [graph[e["source"]][e["destination"]][e["key"]] for e in result["edges"]]
                assert result["distance_meters"] == sum(d["length"] for d in edges)
                assert len(result["geometry"]["coordinates"]) > len(nodes)
                trace = client.post("/api/v1/routes/trace", json=body).json()
                assert (
                    len(trace["positions"]) <= 1500 and trace["steps"][-1]["settled"] == nodes[-1]
                )
                assert trace["route"]["node_ids"] == nodes
