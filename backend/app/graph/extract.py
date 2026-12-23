"""Stream BBBike's LA PBF, retaining complete OSM ways around the coverage polygon."""
import hashlib
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx
import osmium as osm
import shapely
from shapely.geometry import LineString,Polygon,mapping
from app.traffic.sources import DATA,write_json
from app.graph.graph_builder import drivable

OSM=DATA/'raw/osm'
URL='https://download.bbbike.org/osm/bbbike/LosAngeles/LosAngeles.osm.pbf'
PBF=OSM/'LosAngeles.osm.pbf'

def download(refresh=False):
    OSM.mkdir(parents=True,exist_ok=True)
    if PBF.exists() and not refresh:
        return
    with TemporaryDirectory(dir=OSM) as temp:
        partial=Path(temp)/PBF.name
        with httpx.stream('GET',URL,follow_redirects=True,timeout=180) as response, partial.open('wb') as f:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                f.write(chunk)
        if partial.stat().st_size!=int(response.headers.get('Content-Length',partial.stat().st_size)):
            raise ValueError('Incomplete regional extract')
        osm.FileProcessor(partial).header
        partial.replace(PBF)

def file_info():
    with PBF.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    header=osm.FileProcessor(PBF).header
    bounds=header.box()
    return dict(source=URL,extent=[bounds.bottom_left.lon,bounds.bottom_left.lat,bounds.top_right.lon,bounds.top_right.lat],sha256=sha,bytes=PBF.stat().st_size,
        download_date=datetime.fromtimestamp(PBF.stat().st_mtime,timezone.utc).isoformat(),
        osm_timestamp=header.get('osmosis_replication_timestamp') or None,extract_extent=str(header.box()))

def extract(area, xml:Path):
    # Location cache is released before OSMnx constructs its graph.
    def objects():
        # The most recent strip wins at a seam. IDs are unique across inputs.
        for path in [*(OSM/(key+'.osm') for key in STRIPS),PBF]:
            yield from osm.FileProcessor(path).with_locations('sparse_mem_array').with_filter(
                osm.filter.KeyFilter('highway','place','natural','waterway','leisure','railway','amenity'))
    seen=set()
    shapely.prepare(area)
    w,s,e,n=area.bounds
    used={}
    places={}
    context=[]
    def add_place(name,kind,xy):
        if name and kind and shapely.contains_xy(area,*xy):
            places.setdefault(name,dict(name=name,kind=kind,lon=xy[0],lat=xy[1]))
    with osm.SimpleWriter(str(xml),overwrite=True) as writer:
        for obj in objects():
            if obj.is_relation(): continue
            if obj.is_node():
                x,y=obj.location.lon,obj.location.lat
                if w<=x<=e and s<=y<=n:
                    t=dict(obj.tags)
                    kind=t.get('place') or t.get('amenity') or t.get('railway')
                    if kind in {'hospital','city','town','neighbourhood','suburb','quarter','university','station','village'}:
                        add_place(t.get('name'),kind,(x,y))
                continue
            if obj.id in seen:continue
            tags=dict(obj.tags)
            drive=drivable(tags)
            kind=tags.get('natural') or tags.get('leisure') or tags.get('waterway') or tags.get('amenity')
            if not drive and kind not in {'park','water','wood','scrub','river','hospital','university'}:
                continue
            refs=obj.nodes
            if len(refs)<2 or not refs[0].location.valid(): continue
            if not (w-.06 < refs[0].lon < e+.06 and s-.06 < refs[0].lat < n+.06):
                # Long through ways may enter the polygon far from the first point.
                if not any(pt.location.valid() and w<=pt.lon<=e and s<=pt.lat<=n for pt in refs):
                    continue
            if any(not pt.location.valid() for pt in refs):
                raise ValueError(f'Incomplete OSM way {obj.id}')
            coords=[(pt.lon,pt.lat) for pt in refs]
            line=LineString(coords)
            if not area.intersects(line):continue
            seen.add(obj.id)
            name=tags.get('name:en') or tags.get('name')
            if drive:
                writer.add_way(obj)
                for pt,xy in zip(refs,coords):
                    used.setdefault(pt.ref,xy)
            elif line.is_ring or kind=='river':
                geometry=Polygon(line) if line.is_ring else line
                if kind in ('hospital','university'):
                    add_place(name,kind,geometry.representative_point().coords[0])
                if geometry.is_valid:
                    context.append(dict(type='Feature',properties=dict(kind=kind,name=name,ref=None),geometry=mapping(geometry)))
        for ref,xy in used.items():
            writer.add_node(osm.osm.mutable.Node(id=ref,location=xy))
    if not used: raise ValueError('No drivable ways found')
    print(f'{len(used):,} OSM vertices, {len(places)} named locations',flush=True)
    write_json(OSM/'context.json',dict(places=places,context=context))

OVERPASS="https://overpass-api.de/api/interpreter"
# The BBBike LA box ends at -118.5 and 34.2. Overlap both seams.
STRIPS={'west':(34.103,-118.553,34.219,-118.497),
        'northwest':(34.197,-118.503,34.235,-118.39), 'northcentral':(34.197,-118.392,34.235,-118.28), 'northeast':(34.197,-118.282,34.235,-118.169)}
def supplement(refresh=False):
    import xml.etree.ElementTree as ET
    files=[]
    for name,box in STRIPS.items():
        path=OSM/(name+'.osm')
        bbox=','.join(map(str,box))
        query=f'[out:xml][timeout:150];(way[highway]({bbox});way[leisure=park]({bbox});way[natural=water]({bbox});node[place][name]({bbox}););(._;>;);out;'
        if name in ('northcentral','northeast'):
            query=f'[out:xml][timeout:120];way[highway]({bbox});(._;>;);out;'
        if not path.exists() or refresh:
            import time
            for delay in (0,5,15):
                time.sleep(delay)
                res=httpx.get(OVERPASS,params={'data':query},timeout=190,headers={'User-Agent':'ResQRoute/2.0 academic LA road study'})
                if res.status_code not in (502,503,504):break
                print(name, res.status_code,flush=True)
            res.raise_for_status()
            root=ET.fromstring(res.content)
            if root.tag!='osm' or root.find('remark') is not None or not root.findall('way'):
                raise ValueError(root.findtext('remark') or 'Overpass returned no ways')
            path.write_bytes(res.content)
        root=ET.parse(path).getroot()
        files.append(dict(file=path.name,url=OVERPASS,query=query,ways=len(root.findall('way')),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),timestamp=root.find('meta').get('osm_base'),
            download_date=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()))
        print(name,files[-1]['ways'],flush=True)
    return files
