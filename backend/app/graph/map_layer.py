"""Viewport GeoJSON for the offline Leaflet grid, isolated from routing costs."""
import json
from shapely.geometry import box, shape, mapping
from shapely import STRtree

from app.routing.route_geometry import display

class LocalMap:
    def __init__(self, navigation):
        self.nav=navigation
        self.features=navigation.snapshot.basemap['features']
        self.index=STRtree([shape(f['geometry']) for f in self.features])

    def render(self,bbox,zoom):
        bounds=box(*bbox)
        output=[self.features[i] for i in self.index.query(bounds,predicate='intersects')]
        index=self.nav.index
        hits=index.edge_index.query(bounds,predicate='intersects')
        levels={'motorway':9,'trunk':9,'primary':11,'secondary':12,'tertiary':12}
        for u,v,key in index.edges.index.take(hits).tolist():
            edge=self.nav.graph.edges[u,v,key]
            if not edge['oneway'] and u>v:continue
            kind=display(edge.get('highway','road'))
            if zoom<levels.get(kind,13):continue
            props={'kind':kind,'name':display(edge['name']) if edge.get('name') else None,
                   'ref':display(edge['ref']) if edge.get('ref') else None}
            output.append(dict(type='Feature',properties=props,geometry=mapping(edge['geometry'])))
        return json.dumps(dict(type='FeatureCollection',features=output),separators=(',',':')).encode()
