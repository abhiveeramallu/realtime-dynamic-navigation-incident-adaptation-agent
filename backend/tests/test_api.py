import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

API = "/api/v1"
A, B = {"lat": 13.0001, "lon": 79.001}, {"lat": 13, "lon": 79.003}
BODY = {"origin": A, "destination": B}


def test_route_and_snap(client):
    result = client.post(API + "/routes/calculate", json=BODY).json()
    assert result["distance_meters"] == sum(e["length_meters"] for e in result["edges"]) == 230
    assert result["origin"]["original"] == A
    assert result["origin"]["snapped"]["lat"] == 13
    assert 11 < result["origin"]["distance_meters"] < 12
    assert result["destination"]["node_id"] == 3
    assert result["node_ids"] == [1, 2, 3]
    assert result["geometry"]["coordinates"] == [
        [79.001, 13],
        [79.0015, 13.0002],
        [79.002, 13],
        [79.003, 13],
    ]
    assert client.post(API + "/network/snap", json=A).json() == result["origin"]
    same = client.post(API + "/routes/calculate", json=dict(origin=A, destination=A)).json()
    assert same["distance_meters"] == 0 and len(same["geometry"]["coordinates"]) == 2
    trace = client.post(API + "/routes/trace", json=BODY).json()
    assert trace["sampled"] and len(trace["steps"]) == len(trace["positions"]) == 2
    assert trace["steps"][-1]["settled"] == 3 and trace["steps"][-1]["visited_nodes"] == 3


def test_network(client):
    assert client.get(API + "/health").json()["graph_available"]
    assert client.get(API + "/network/metadata").json()["node_count"] == 5
    assert client.get(API + "/network/nodes/1").json()["outgoing"] == 3
    assert client.get(API + "/network/edges/1/2/7").json()["key"] == 7
    assert client.get(API + "/network/edges/2/1/0").status_code == 404
    assert client.get(API + "/network/nodes/11").status_code == 404
    assert client.get(API + "/network/nodes?bbox=79,12,79.0031,14").json()["total"] == 3
    assert client.get(API + "/network/edges?bbox=79.0014,12,79.0016,14").json()["total"] == 3
    assert client.get(API + "/network/nodes?bbox=1,2,0,0").status_code == 422
    assert (
        client.post(API + "/routes/calculate", json=dict(origin=B, destination=A)).status_code
        == 409
    )
    assert client.post(API + "/routes/calculate", json={**BODY, "mode": "live"}).status_code == 422


@pytest.mark.parametrize("coords", [(91, 1), (1, -181), (0, 0)])
def test_bad_selection(client, coords):
    assert (
        client.post(API + "/network/snap", json=dict(zip(("lat", "lon"), coords))).status_code
        == 422
    )


def test_no_cache(tmp_path):
    with TestClient(create_app(Settings(graph_dir=tmp_path))) as client:
        assert client.get(API + "/health").json()["status"] == "degraded"
        assert client.post(API + "/routes/calculate", json=BODY).status_code == 503
