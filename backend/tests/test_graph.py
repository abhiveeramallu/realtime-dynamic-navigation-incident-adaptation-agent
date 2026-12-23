import pytest

from app.graph.graph_builder import drivable, speed
from app.graph.graph_validator import validate


def test_reload(storage):
    g = storage.load().graph
    assert g.is_multigraph() and g.is_directed()
    assert g.nodes[1]["x"] == 79.001
    assert g[1][2][7]["geometry"].coords[1] == (79.0015, 13.0002)
    assert g[2][3][0]["baseline_speed_kmph"] == 25
    assert g[2][3][0]["speed_source"] == "fallback"
    assert g[2][3][0]["dynamic_travel_time_seconds"] is None


@pytest.mark.parametrize(
    "attr", ["length_meters", "baseline_speed_kmph", "baseline_travel_time_seconds"]
)
def test_bad_cost(graph, attr):
    graph[1][2][0][attr] = -1
    with pytest.raises(ValueError):
        validate(graph)


def test_nodes_and_shape(graph):
    graph.nodes[3]["y"] = 95
    with pytest.raises(ValueError, match="node"):
        validate(graph)
    graph.nodes[3]["y"] = 13
    graph[1][2][7]["geometry"] = graph[1][2][7]["geometry"].reverse()
    with pytest.raises(ValueError, match="geometry"):
        validate(graph)


def test_drive_filter_and_speeds():
    assert not drivable({"highway": "footway"})
    assert not drivable({"highway": "primary", "motor_vehicle": "no"})
    assert not drivable({"highway": "residential", "access": "private"})
    assert drivable({"highway": "primary", "oneway": "-1"})
    assert speed({"maxspeed": "30 mph"})[0] == pytest.approx(48.28032)
    assert speed({"maxspeed": "signals", "highway": "primary"}) == (50, "fallback")
    assert speed({}) == (25, "fallback")


def test_osm_shape_points_are_not_junctions():
    from pathlib import Path

    from xml.etree import ElementTree as ET
    from shapely.geometry import box
    from app.graph.graph_builder import build_network

    path=Path(__file__).with_name('la_way.osm')
    graph=build_network(path,box(-118.54,34.17,-118.53,34.18))
    validate(graph)
    assert len(graph)==2 and graph.number_of_edges()==1
    edge=graph[295421038][295421045][0]
    assert edge['osmid']==26960094 and edge['oneway']
    root=ET.parse(path)
    coords={n.get('id'):(float(n.get('lon')),float(n.get('lat'))) for n in root.findall('node')}
    assert list(edge['geometry'].coords)==[coords[r.get('ref')] for r in root.findall('way/nd')]


def test_invalid_snapshot_does_not_replace_working_files(storage):
    snapshot = storage.load()
    snapshot.metadata.node_count += 1
    with pytest.raises(ValueError, match="counts"):
        storage.save(snapshot)
    assert len(storage.load().graph) == 5
