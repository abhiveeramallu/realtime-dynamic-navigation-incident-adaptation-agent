"""Pinned file identities from Zenodo 5146275 and the original DCRNN Git tree."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'data'
RAW = DATA / 'raw/metr_la'
PROCESSED = DATA / 'processed/metr_la'
REPORTS = DATA / 'reports'
MAPPINGS = DATA / 'mappings'
CSV = 'METR-LA.csv'
SOURCE = 'https://raw.githubusercontent.com/liyaguang/DCRNN/master/data/sensor_graph/'
DISTANCES = 'distances_la_2012.csv'
FILES = {
    DISTANCES: (6393348, '759d2bc751c89b91fd63dc1fc8ceba904a85b1c2'),
    CSV: (72802450, 'd3adaa79856bf610f25558fc242c7190'),
    'graph_sensor_ids.txt': (1448, 'e2df0228c6ae79e5016b0dbbce52f7e7879bf2f7'),
    'graph_sensor_locations.csv': (6341, 'd0bb95872860d274678d2dff4ab52ce51f74b706'),
    'adj_mx.pkl': (680459, 'a15a5904a83e7f13fe94d32fcd45c00f163ffd97'),
}

SHA256 = {'METR-LA.csv': '5fa498de0c90f5ff9b67e7cf9654bec031a803b320a8eb13d48021b9983bec82', 'adj_mx.pkl': 'a35687c6e15aa228dc45027b0ed2a0ea0f4ec78f573deb992c595092d12f61b3', 'distances_la_2012.csv': 'a576a2a3e28dbb959be6da22688e24dd1b246b81264595e129147c256cd53de5', 'graph_sensor_ids.txt': '3ba026caa2e6263ab0ea54b0fa1b125dbfa7216544cd05313b555e826292b990', 'graph_sensor_locations.csv': 'eb8ea96e07358b45d0e4ba3b89c2673fa20c54af50150249e627389e749ade6f'}

def verify(name: str, content: bytes):
    size, expected = FILES[name]
    if len(content) != size:
        raise ValueError(f'{name}: expected {size} bytes, received {len(content)}')
    actual = (hashlib.md5(content, usedforsecurity=False).hexdigest() if name == CSV else
              hashlib.sha1(f'blob {size}\0'.encode()+content,usedforsecurity=False).hexdigest())
    if actual != expected or hashlib.sha256(content).hexdigest()!=SHA256[name]:
        raise ValueError(f'File differs from upstream manifest: {name}')
    return hashlib.sha256(content).hexdigest()

def write_json(path: Path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')

def acquire():
    RAW.mkdir(parents=True,exist_ok=True)
    provenance=RAW/'provenance.json'
    manifest=json.loads(provenance.read_text()) if provenance.exists() else {}
    with httpx.Client(follow_redirects=True,timeout=150,headers={'User-Agent':'ResQRoute/2.0 academic research'}) as client:
        for name in FILES:
            path=RAW/name
            url='https://zenodo.org/records/5146275/files/METR-LA.csv?download=1' if name==CSV else SOURCE+name
            if path.exists():
                content=path.read_bytes()
            else:
                print('Requesting',url,flush=True)
                response=client.get(url)
                response.raise_for_status()
                if 'html' in response.headers.get('content-type',''):
                    raise ValueError('Expected a data file, received HTML')
                content=response.content
            sha=verify(name,content)
            if not path.exists():
                with path.open('xb') as f:
                    f.write(content)
            manifest[name]=dict(url=url,bytes=len(content),sha256=sha,
                downloaded_at=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(),
                upstream_id=FILES[name][1])
            write_json(provenance,manifest)
            print(name,len(content),sha,flush=True)
