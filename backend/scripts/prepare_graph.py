"""Run from backend with python -m scripts.prepare_graph."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import ROOT, Settings
from app.graph.extract import download
from app.graph.graph_builder import build_network
from app.graph.graph_loader import GraphMLStore, Snapshot
from app.schemas.models import Metadata, Place


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-xml", type=Path, help="Reuse an existing Overpass extract instead of downloading"
    )
    args = parser.parse_args()
    config = Settings()
    path = args.from_xml or ROOT / "data/raw/network.osm"
    if not args.from_xml:
        download(config, path)
    graph, places, basemap, timestamp = build_network(path, config)
    meta = Metadata(
        region=config.region,
        bbox=config.bbox,
        source="OpenStreetMap contributors via Overpass / OSMnx",
        download_date=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        osm_timestamp=timestamp,
        graph_version=uuid4().hex,
        node_count=len(graph),
        edge_count=graph.number_of_edges(),
        max_snap_m=config.max_snap_m,
    )
    store = GraphMLStore(config.graph_dir)
    store.save(Snapshot(graph, meta, [Place(**p) for p in places], basemap))
    print(meta.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
