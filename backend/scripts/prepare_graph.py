"""Prepare LA roads after validating METR-LA and computing its sensor hull."""
import json
from argparse import ArgumentParser
from datetime import datetime, timezone
from uuid import uuid4
from shapely.geometry import shape

from app.config import REGION, Settings
from app.graph.extract import OSM, download, extract, file_info, supplement, STRIPS
from app.graph.graph_builder import build_network,context_for
from app.graph.graph_loader import GraphMLStore,Snapshot
from app.schemas.models import Metadata,Place
from app.traffic.sources import REPORTS,write_json
from app.traffic.dataset import coordinates

def main():
    parser=ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--refresh',action='store_true',help='Replace the cached regional PBF')
    group.add_argument('--reuse-xml',action='store_true',help='Reuse drive.osm and context.json after extraction')
    args=parser.parse_args()
    config=Settings()
    area=shape(json.loads((REPORTS/'boundary.geojson').read_text()))
    if not all(area.contains(point) for point in sensor_points()):
        raise ValueError('Boundary excludes at least one sensor')
    xml=OSM/'drive.osm'
    if not args.reuse_xml:
        download(args.refresh)
        info=file_info()
        from shapely.geometry import box
        from shapely import union_all
        info['supplements']=supplement(args.refresh)
        coverage=union_all([box(*info['extent']),*[box(w,s,e,n) for s,w,n,e in STRIPS.values()]])
        if not coverage.covers(area):
            raise ValueError('OSM sources do not cover the full sensor region')
        print(info,flush=True)
        extract(area,xml)
        write_json(OSM/'source.json',{**info,'bbox':list(area.bounds)})
    info=json.loads((OSM/'source.json').read_text())
    if list(area.bounds)!=info['bbox']:
        raise ValueError('Stale XML cache')
    graph=build_network(xml,area)
    places,context=context_for(graph,OSM/'context.json')
    meta=Metadata(region=REGION,bbox=area.bounds,source="OpenStreetMap contributors via BBBike + Overpass / OSMnx",
        download_date=info['download_date'],osm_timestamp=info['osm_timestamp'],
        extracted_at=datetime.now(timezone.utc).isoformat(),graph_version=uuid4().hex,
        node_count=len(graph),edge_count=graph.number_of_edges(),max_snap_m=config.max_snap_m)
    GraphMLStore(config.graph_dir).save(Snapshot(graph,meta,[Place(**p) for p in places],context))
    write_json(REPORTS/'osm_source.json',{**info,'graph_version':meta.graph_version})
    print(meta.model_dump_json(indent=2))

def sensor_points():
    from shapely.geometry import Point
    return [Point(p.longitude,p.latitude) for p in coordinates().itertuples()]

if __name__=='__main__':
    main()
