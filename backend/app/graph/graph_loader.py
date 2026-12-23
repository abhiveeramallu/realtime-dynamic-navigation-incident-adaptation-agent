import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

import networkx as nx
import osmnx as ox

from app.graph.graph_builder import FUTURE
from app.graph.graph_validator import validate
from app.schemas.models import Metadata, Place


@dataclass
class Snapshot:
    graph: nx.MultiDiGraph
    metadata: Metadata
    places: list[Place]
    basemap: dict


class GraphStore(Protocol):
    def load(self) -> Snapshot: ...
    def save(self, snapshot: Snapshot) -> None: ...


class GraphMLStore:
    def __init__(self, directory: Path):
        self.directory = directory

    def save(self, snapshot: Snapshot) -> None:
        validate(snapshot.graph)
        self.directory.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(dir=self.directory) as tmp:
            dest = Path(tmp)
            graph = snapshot.graph.copy()
            graph.graph["graph_version"] = snapshot.metadata.graph_version
            # GraphML has no null scalar. Omit uninitialized weights on disk.
            for _, _, data in graph.edges(data=True):
                for field in FUTURE:
                    if data.get(field) is None:
                        data.pop(field, None)
            ox.save_graphml(graph, dest / "network.graphml.gz")
            (dest / "places.json").write_text(
                json.dumps([p.model_dump() for p in snapshot.places], ensure_ascii=False)
            )
            (dest / "map.geojson").write_text(
                json.dumps(snapshot.basemap, ensure_ascii=False, separators=(",", ":"))
            )
            (dest / "metadata.json").write_text(snapshot.metadata.model_dump_json(indent=2))
            # Reject a broken round trip before replacing the working files.
            reloaded = GraphMLStore(dest).load().graph
            if set(graph.edges(keys=True)) != set(reloaded.edges(keys=True)):
                raise ValueError("Edge identities changed during serialization")
            for file in ("network.graphml.gz", "places.json", "map.geojson", "metadata.json"):
                (dest / file).replace(self.directory / file)

    def load(self) -> Snapshot:
        meta = Metadata.model_validate_json((self.directory / "metadata.json").read_text())
        graph = ox.load_graphml(
            self.directory / "network.graphml.gz",
            edge_dtypes={
                "length_meters": float,
                "baseline_speed_kmph": float,
                "baseline_travel_time_seconds": float,
            },
        )
        if (graph.graph.get("graph_version"), len(graph), graph.number_of_edges()) != (
            meta.graph_version,
            meta.node_count,
            meta.edge_count,
        ):
            raise ValueError("Graph and metadata versions or counts differ")
        for _, _, attrs in graph.edges(data=True):
            for field in FUTURE:
                attrs.setdefault(field, None)
        validate(graph)
        places = [Place(**p) for p in json.loads((self.directory / "places.json").read_text())]
        return Snapshot(
            graph, meta, places, json.loads((self.directory / "map.geojson").read_text())
        )
