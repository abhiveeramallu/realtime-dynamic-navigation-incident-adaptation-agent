"""Metric point-to-polyline candidates with conservative, auditable tie handling."""
import csv
import gzip
from dataclasses import dataclass
from functools import lru_cache

import geopandas as gpd
import networkx as nx
from pyproj import Transformer

from app.routing.cost_provider import EdgeKey
from app.routing.route_geometry import display
from app.traffic.dataset import coordinates,sensor_graph
from app.traffic.sources import MAPPINGS,REPORTS,write_json

CRS='EPSG:32611'
RADIUS=75

@dataclass
class Candidate:
    edge: EdgeKey
    distance: float
    road_class: str
    ref: str
    along: float
    length: float
    snapped: tuple[float,float]
    support: float=0.

    @property
    def score(self):
        # Lower is better. METR-LA measures freeway corridors.
        penalty={'motorway':0,'motorway_link':14,'trunk':20}.get(self.road_class,40)
        return self.distance + penalty - 6*self.support

def classify(candidates):
    if not candidates:return 'unresolved',0.,None
    candidates.sort(key=lambda c:(c.score,c.edge))
    best=candidates[0]
    gap=candidates[1].score-best.score if len(candidates)>1 else RADIUS
    confidence=round(.48*max(0,1-best.distance/30)+.32*min(1,gap/15)+.2*best.support,3)
    if best.distance>25 or best.road_class!='motorway':
        return 'unresolved',min(confidence,.35),gap
    if gap<5 or best.distance>14 or confidence<.55:
        return 'ambiguous',min(confidence,.54),gap
    return 'matched',confidence,gap

def candidates_for(graph,df):
    keys=list(graph.edges(keys=True))
    roads=gpd.GeoSeries([graph.edges[k]['geometry'] for k in keys],crs=4326).to_crs(CRS)
    points=gpd.GeoSeries(gpd.points_from_xy(df.longitude,df.latitude),crs=4326).to_crs(CRS)
    back=Transformer.from_crs(CRS,4326,always_xy=True)
    result={}
    for sid,point in zip(df.sensor_id,points):
        choices=[]
        for i in roads.sindex.query(point,predicate='dwithin',distance=RADIUS):
            shape=roads.iloc[i]
            along=shape.project(point)
            foot=shape.interpolate(along)
            edge=keys[i]
            d=graph.edges[edge]
            choices.append(Candidate(edge,point.distance(foot),display(d.get('highway','road')),
               display(d.get('ref','')),along,shape.length,back.transform(foot.x,foot.y)))
        result[sid]=choices
    return result,dict(zip(df.sensor_id,points))

def add_context(graph,relationships,choices,points):
    # Sensor adjacency supplies weak corridor evidence, never a direction label.
    freeway=nx.MultiDiGraph()
    for u,v,k,d in graph.edges(keys=True,data=True):
        if d.get('highway') in {'motorway','motorway_link'}:
            freeway.add_edge(u,v,key=k,length=d['length_meters'])
    @lru_cache(maxsize=512)
    def downstream(node):
        return nx.single_source_dijkstra_path_length(freeway,node,cutoff=6000,weight='length')
    def connected(a,b,span):
        if a.edge==b.edge:
            return b.along>=a.along
        between=downstream(a.edge[1]).get(b.edge[0],float('inf'))
        return a.length-a.along+between+b.along <= span*1.65+300
    anchors={}
    for sid,options in choices.items():
        main=sorted((c for c in options if c.road_class=='motorway'),key=lambda c:c.distance)
        if main and main[0].distance<=14 and (len(main)==1 or main[1].distance-main[0].distance>=5):
            anchors[sid]=main[0]
    for sid,options in choices.items():
        neighbors=set(relationships.successors(sid))|set(relationships.predecessors(sid))
        for c in options:
            if c.road_class not in ('motorway','motorway_link'):continue
            evidence=mass=0.
            for neighbor in sorted(neighbors & anchors.keys()):
                span=points[sid].distance(points[neighbor])
                if not 80<=span<=3500: continue
                b=anchors[neighbor]
                refs=lambda candidate:{r.strip() for r in candidate.ref.split(';') if r and 'Hist' not in r}
                common=bool(refs(c)&refs(b))
                for u,v,start,end in [(sid,neighbor,c,b),(neighbor,sid,b,c)]:
                    if relationships.has_edge(u,v):
                        w=relationships[u][v]['weight']
                        evidence+=w*(.25*common+.75*connected(start,end,span))
                        mass+=w
            c.support=evidence/mass if mass else 0.

def coverage_report(graph,rows,version):
    matched=[r for r in rows if r['status']=='matched']
    monitored={(r['source'],r['destination'],r['key']) for r in matched}
    total=graph.number_of_edges()
    meters=sum(d['length_meters'] for _,_,d in graph.edges(data=True))
    covered=sum(graph.edges[k]['length_meters'] for k in monitored)
    return dict(graph_version=version,sensors=len(rows),matched=len(matched),
        ambiguous=sum(r['status']=='ambiguous' for r in rows),
        unresolved=sum(r['status']=='unresolved' for r in rows),
        verified_directions=0,monitored_edges=len(monitored),unmonitored_edges=total-len(monitored),
        total_edges=total,monitored_length_m=covered,total_length_m=meters,
        edge_percent=100*len(monitored)/total,length_percent=100*covered/meters,
        note="Provisional matched directed edges only. Sensor directions unverified. Length is the sum of whole linked edges, not continuous measurement.")

def match(snapshot):
    df=coordinates()
    graph=snapshot.graph
    version=snapshot.metadata.graph_version
    choices,points=candidates_for(graph,df)
    add_context(graph,sensor_graph(),choices,points)
    rows=[]
    for sensor in df.itertuples():
        options=choices[sensor.sensor_id]
        status,confidence,gap=classify(options)
        c=options[0] if options else None
        edge=c.edge if c else (None,None,None)
        d=graph.edges[edge] if c else {}
        rows.append(dict(sensor_id=sensor.sensor_id,latitude=sensor.latitude,longitude=sensor.longitude,
            source=edge[0],destination=edge[1],key=edge[2],osmid=display(d.get('osmid','')),
            name=display(d.get('name','')),highway=c.road_class if c else '',ref=c.ref if c else '',
            distance_m=round(c.distance,3) if c else None,direction_status='unverified',
            confidence=confidence,status=status,road_lon=c.snapped[0] if c else None,
            road_lat=c.snapped[1] if c else None,candidates=len(options),
            margin=round(gap,3) if gap is not None else None,neighbor_support=round(c.support,4) if c else None,
            graph_version=version))
    MAPPINGS.mkdir(exist_ok=True,parents=True)
    with (MAPPINGS/'sensor_to_road.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    monitored={(r['source'],r['destination'],r['key']) for r in rows if r['status']=='matched'}
    with gzip.open(MAPPINGS/'unmonitored_edges.csv.gz','wt',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['source','destination','key','name','length_meters'])
        for k in graph.edges(keys=True):
            d=graph.edges[k]
            if k not in monitored:
                writer.writerow([*k,display(d.get('name','')),d['length_meters']])
    report=coverage_report(graph,rows,version)
    write_json(REPORTS/'coverage.json',report)
    write_json(REPORTS/'mapping_quality.json',dict(**report,projection=CRS,search_radius_m=RADIUS,
        interpretation="Only matched rows are accepted. Others describe the best candidate for manual review. Confidence is a heuristic score, not a probability.",
        review=[r for r in rows if r['status']!='matched']))
    return report
