"""Compare the two baseline costs on real trips using the current keyed snapshot."""
import csv
import math

from app.config import Settings
from app.graph.graph_loader import GraphMLStore
from app.routing.networkx_router import reference
from app.schemas.models import Mode,Point,RouteRequest
from app.services.navigation import Navigation
from app.traffic.sources import MAPPINGS,REPORTS,write_json

TRIPS=[('Hollywood','Los Angeles General Medical Center'),
       ('Studio City','Glendale Memorial Hospital')]

def inspect(nav):
    places={p.name:Point(lat=p.lat,lon=p.lon) for p in nav.snapshot.places}
    with (MAPPINGS/'sensor_to_road.csv').open() as f:
        records=list(csv.DictReader(f))
    if any(r['graph_version']!=nav.metadata.graph_version for r in records):
        raise ValueError('Run map_sensors again')
    seen={(int(r['source']),int(r['destination']),int(r['key'])) for r in records if r['status']=='matched'}
    output=[]
    for a,b in TRIPS:
        for mode in Mode:
            r=nav.calculate(RouteRequest(origin=places[a],destination=places[b],mode=mode))
            keys=[(e.source,e.destination,e.key) for e in r.edges]
            ref,_=reference(nav.graph,r.node_ids[0],r.node_ids[-1],mode)
            cost=r.distance_meters if mode==Mode.distance else r.estimated_travel_time_seconds
            expected=[r.geometry.coordinates[0]]
            for key in keys:
                shape=nav.graph.edges[key]['geometry'].coords
                if shape[0]!=expected[-1]:raise ValueError('Discontinuous route')
                expected.extend(shape[1:])
            if (not math.isclose(cost,ref,rel_tol=1e-10) or r.geometry.coordinates!=expected or
                r.distance_meters!=sum(nav.graph.edges[k]['length'] for k in keys)):
                raise ValueError('Route does not agree with its graph')
            output.append(dict(origin=a,destination=b,mode=mode.value,edges=len(keys),
                 distance_m=r.distance_meters,seconds=r.estimated_travel_time_seconds,
                 snap_m=[r.origin.distance_meters,r.destination.distance_meters],
                 monitored=len(seen.intersection(keys)),reference_cost=ref,
                 coordinates=len(expected),visited=r.stats.visited_nodes))
    return output

if __name__=='__main__':
    cfg=Settings()
    nav=Navigation(GraphMLStore(cfg.graph_dir).load(),cfg.max_snap_m)
    report=dict(graph_version=nav.metadata.graph_version,trips=inspect(nav))
    write_json(REPORTS/'routes.json',report)
    print(report)
