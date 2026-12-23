"""Build a single contiguous extraction polygon spanning every sensor."""
import json
import geopandas as gpd
import numpy as np
from shapely.geometry import mapping
from sklearn.cluster import DBSCAN
from app.traffic.sources import REPORTS,PROCESSED,write_json
from app.traffic.dataset import coordinates

UTM='EPSG:32611'
BUFFER_M=1200

def analyze():
    df=coordinates()
    if json.loads((PROCESSED/'ids.json').read_text())!=df.sensor_id.tolist():
        raise ValueError('Run dataset validation before computing coverage')
    points=gpd.GeoSeries(gpd.points_from_xy(df.longitude,df.latitude),crs=4326)
    projected=points.to_crs(UTM)
    hull=projected.union_all().convex_hull.buffer(BUFFER_M)
    outline=gpd.GeoSeries([hull],crs=UTM).to_crs(4326).iloc[0]
    if not points.within(outline).all():
        raise ValueError("Coverage excludes sensors")
    labels=DBSCAN(eps=1100,min_samples=3).fit_predict(np.c_[projected.x,projected.y])
    clusters=[]
    for group in np.unique(labels):
        part=points[labels==group]
        clusters.append(dict(cluster=int(group),sensors=len(part),bbox=part.total_bounds.tolist(),
                            ids=df[labels==group].sensor_id.tolist()))
    area=hull.area/1e6
    report=dict(sensor_bounds=points.total_bounds.tolist(),bbox=list(outline.bounds),buffer_m=BUFFER_M,
                strategy="Convex hull of all locations, plus a metric buffer",projection=UTM,
                area_km2=area,density_per_km2=len(points)/area,excluded=[],cluster_method='DBSCAN, 1100 m, min 3, -1 is noise',
                clusters=clusters)
    write_json(REPORTS/'geography.json',report)
    write_json(REPORTS/'boundary.geojson',mapping(outline))
    print({**report,'clusters':[(c['cluster'],c['sensors']) for c in clusters]})

if __name__=='__main__':
    analyze()
