"""Validate the unmodified benchmark, then persist only non-executable arrays."""
import io
import pickle
from app.traffic.sources import DISTANCES
import numpy as np
import pandas as pd
import networkx as nx
from app.traffic.sources import CSV,FILES,RAW,REPORTS,PROCESSED,verify,write_json

ZONE="America/Los_Angeles"
MPH_TO_KMH=1.609344
ADJ_SHA="a35687c6e15aa228dc45027b0ed2a0ea0f4ec78f573deb992c595092d12f61b3"

class MatrixReader(pickle.Unpickler):
    # Protocol 0, Python 2 NumPy artifact. No imports controlled by input.
    def find_class(self,module,name):
        allowed={("numpy.core.multiarray","_reconstruct"):np._core.multiarray._reconstruct,
                 ("numpy","ndarray"):np.ndarray,("numpy","dtype"):np.dtype}
        if (module,name) not in allowed:
            raise pickle.UnpicklingError("Unsupported global")
        return allowed[module,name]

def read_adjacency(content:bytes, ids:list[str]):
    if verify('adj_mx.pkl',content)!=ADJ_SHA:
        raise ValueError("Unexpected adjacency digest")
    order,index,matrix=MatrixReader(io.BytesIO(content),encoding="latin1").load()
    if order!=ids or index!={s:i for i,s in enumerate(ids)}:
        raise ValueError("Adjacency ID ordering mismatch")
    if (matrix.shape!=(len(ids),len(ids)) or not np.isfinite(matrix).all() or
            np.any(matrix<0) or np.any(matrix>1)):
        raise ValueError("Invalid adjacency weights or dimensions")
    return matrix

def distance_table(ids: list[str],matrix):
    """Recompute the reference adjacency from upstream directed costs, without fitting a model."""
    costs=pd.read_csv(RAW/DISTANCES,dtype={"from":str,"to":str})
    costs=costs[costs["from"].isin(ids)&costs["to"].isin(ids)]
    table=costs.pivot(index="from",columns="to",values="cost").reindex(index=ids,columns=ids)
    d=table.fillna(np.inf).to_numpy(dtype="float32")
    rebuilt=np.exp(-np.square(d/d[np.isfinite(d)].std()))
    rebuilt[rebuilt<.1]=0
    if not np.allclose(matrix,rebuilt,atol=1e-6,rtol=0):
        raise ValueError("Supplied matrix disagrees with DCRNN distance table")
    return d

def coordinates():
    locations=pd.read_csv(RAW/'graph_sensor_locations.csv',dtype={'sensor_id':str})
    if not (locations.latitude.between(-90,90).all() and locations.longitude.between(-180,180).all()
            and locations.sensor_id.is_unique and locations['index'].tolist()==list(range(207))):
        raise ValueError("Invalid sensor metadata")
    return locations

def sensor_graph(directory=PROCESSED):
    import json
    ids=json.loads((directory/'ids.json').read_text())
    graph=nx.from_numpy_array(np.load(directory/'adjacency.npy',allow_pickle=False),create_using=nx.DiGraph)
    return nx.relabel_nodes(graph,dict(enumerate(ids)))

def valid_mask(values):
    return np.isfinite(values) & (values>0) & (values<=100)

def validate_dataset():
    for name in FILES:
        verify(name,(RAW/name).read_bytes())
    ids=(RAW/'graph_sensor_ids.txt').read_text().strip().split(',')
    observations=pd.read_csv(RAW/CSV,index_col=0,parse_dates=True)
    locations=coordinates()
    if observations.shape!=(34272,207) or len(set(ids))!=207:
        raise ValueError("Expected 34,272 rows and 207 unique sensors")
    if ids!=list(observations.columns) or locations.sensor_id.tolist()!=ids:
        raise ValueError("Sensor ID or order mismatch")
    matrix=read_adjacency((RAW/'adj_mx.pkl').read_bytes(),ids)
    distance_table(ids,matrix)
    times=observations.index
    if not times.equals(pd.date_range('2012-03-01 00:00','2012-06-27 23:55',freq='5min')):
        raise ValueError("Timestamp range, ordering or spacing changed")
    values=observations.to_numpy(dtype=np.float64)
    mask=valid_mask(values)
    # Local wall-clock labels, no UTC conversion. Preserve all 12 gap rows.
    local=times.tz_localize(ZONE,nonexistent='NaT',ambiguous='raise')
    gap=local.isna()
    if gap.sum()!=12 or not np.all(values[gap]==0):
        raise ValueError('Recheck source timezone and DST gap')
    PROCESSED.mkdir(exist_ok=True,parents=True)
    arrays={'mph':values,'observed':mask,'timestamps':times.to_numpy(dtype='datetime64[m]'),
            'adjacency':matrix,'calendar':np.column_stack([times.dayofweek,times.hour,times.minute,gap]).astype('uint8')}
    for key,array in arrays.items():
        np.save(PROCESSED/(key+'.npy'),array,allow_pickle=False)
    write_json(PROCESSED/'ids.json',ids)
    report=dict(dataset='METR-LA',sensors=len(ids),timestamps=len(times),start=times[0].isoformat(),
            end=times[-1].isoformat(),interval_minutes=5,units='mph',kmh_per_mph=MPH_TO_KMH,
            timezone=ZONE,source_clock='naive wall time, Los Angeles inferred from spring DST gap',
            nonexistent_rows=int(gap.sum()),duplicates=int(times.duplicated().sum()),chronological=times.is_monotonic_increasing,
            nulls=int(np.isnan(values).sum()),zero_speeds=int((values==0).sum()),
            invalid_speeds=int((np.isinf(values)|(values<0)|(values>100)).sum()),
            missing=int((~mask).sum()),observed=int(mask.sum()),missing_fraction=float((~mask).mean()),
            all_missing_rows=int((~mask.any(axis=1)).sum()),minimum_observed_mph=float(values[mask].min()),
            maximum_mph=float(values.max()),adjacency_shape=list(matrix.shape),order_verified=True,
            weighted_relationships=int(np.count_nonzero(matrix)),coordinates_valid=True,
            unique_locations=int(locations[['latitude','longitude']].drop_duplicates().shape[0]))
    write_json(REPORTS/'validation.json',report)
    return report
