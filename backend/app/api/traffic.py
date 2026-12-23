from datetime import date
from app.schemas.traffic import History
from typing import Annotated
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from app.api.routes import boundary
from app.schemas.traffic import Coverage,DatasetInfo,MappingDetail,Sensor,SensorList,Validation
from app.traffic.store import Traffic

router=APIRouter(prefix="/api/v1")

def traffic(request: Request)->Traffic:
    value=request.app.state.traffic
    if value is None:
        raise HTTPException(503,'METR-LA data unavailable. Validate data and remap sensors for this snapshot.')
    return value

Data=Annotated[Traffic,Depends(traffic)]

@router.get('/dataset/metadata')
def dataset(data:Data)->DatasetInfo:
    return data.meta

@router.get('/dataset/validation')
def validation(data:Data)->Validation:
    return data.validation

@router.get('/network/coverage')
def coverage(data:Data)->Coverage:
    return data.coverage

@router.get('/sensors')
def sensors(data:Data,bbox:str|None=None,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=250))->SensorList:
    entries=list(data.sensors.values())
    if bbox:
        w,s,e,n=boundary(bbox)
        entries=[entry for entry in entries if w<=entry.longitude<=e and s<=entry.latitude<=n]
    return SensorList(items=entries[offset:offset+limit],total=len(entries),offset=offset)

@router.get('/sensors/{sensor_id}')
def sensor(sensor_id:str,data:Data)->Sensor:
    if sensor_id not in data.sensors:
        raise HTTPException(404,'Unknown METR-LA sensor ID')
    return data.sensors[sensor_id]

@router.get('/sensors/{sensor_id}/mapping')
def mapping(sensor_id:str,data:Data)->MappingDetail:
    entry=sensor(sensor_id,data)
    reasons={'matched':'Provisional spatial match. Travel direction is unverified.',
             'ambiguous':'Competing geometries or insufficient separation. Candidate excluded from coverage.',
             'unresolved':'No acceptable freeway mainline match. Candidate excluded from coverage.'}
    return MappingDetail(candidate=entry,accepted=entry.status=='matched',reason=reasons[entry.status])

@router.get('/sensors/{sensor_id}/history')
def history(sensor_id:str,data:Data,day:date=date(2012,3,1))->History:
    sensor(sensor_id,data)
    try:
        return data.history(sensor_id,day)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
