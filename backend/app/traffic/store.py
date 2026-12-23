from datetime import date
from zoneinfo import ZoneInfo
from app.schemas.traffic import History,Observation,Weekday
import csv
import json
import numpy as np

from app.schemas.models import Line
from app.schemas.traffic import Coverage,DatasetInfo,DatasetMeta,Sensor,Validation
from app.traffic.sources import MAPPINGS,PROCESSED,RAW,REPORTS

class Traffic:
    """Snapshot-bound read-only join. No pickles or historical routing costs at runtime."""
    def __init__(self,nav):
        self.validation=Validation.model_validate_json((REPORTS/'validation.json').read_text())
        self.meta=DatasetInfo(**self.validation.model_dump(include=set(DatasetMeta.model_fields)),
            files=json.loads((RAW/'provenance.json').read_text()))
        self.coverage=Coverage.model_validate_json((REPORTS/'coverage.json').read_text())
        if self.coverage.graph_version!=nav.metadata.graph_version:
            raise ValueError("Run map_sensors for this graph version")
        ids=json.loads((PROCESSED/'ids.json').read_text())
        self.columns={sid:i for i,sid in enumerate(ids)}
        self.sensors={}
        with (MAPPINGS/'sensor_to_road.csv').open() as file:
            for record in csv.DictReader(file):
                for field in ('source','destination','key','road_lat','road_lon','distance_m','margin','neighbor_support'):
                    if record[field]=='':record[field]=None
                sensor=Sensor.model_validate(record)
                if sensor.graph_version!=nav.metadata.graph_version or sensor.sensor_id in self.sensors:
                    raise ValueError('Stale or duplicated sensor mapping')
                if sensor.source is not None:
                    key=(sensor.source,sensor.destination,sensor.key)
                    d=nav.graph.edges[key]
                    sensor.geometry=Line(coordinates=list(d['geometry'].coords))
                self.sensors[sensor.sensor_id]=sensor
        if list(self.sensors)!=ids or len(ids)!=self.meta.sensors:
            raise ValueError('Sensor IDs disagree with historical tensor')
        def load(name):
            return np.load(PROCESSED/(name+'.npy'),allow_pickle=False,mmap_mode='r')
        self.speeds=load('mph')
        self.mask=load('observed')
        self.times=load('timestamps')
        self.calendar=load('calendar')
        if self.speeds.shape!=self.mask.shape or self.speeds.shape!=(self.meta.timestamps,len(ids)):
            raise ValueError('Observation shape mismatch')
        self.monitored={(s.source,s.destination,s.key) for s in self.sensors.values() if s.status=='matched'}
        if len(self.monitored)!=self.coverage.monitored_edges:
            raise ValueError('Incorrect monitored edge count')
        if self.times.shape!=(self.meta.timestamps,) or self.calendar.shape!=(self.meta.timestamps,4):
            raise ValueError("Time feature shape mismatch")
        if (len(self.monitored)+self.coverage.unmonitored_edges!=nav.graph.number_of_edges() or
            any(sum(s.status==status for s in self.sensors.values())!=getattr(self.coverage,status)
                for status in ('matched','ambiguous','unresolved'))):
            raise ValueError("Coverage counts disagree with mapping")

    def history(self, sensor_id: str, day: date) -> History:
        column=self.columns[sensor_id]
        zone=ZoneInfo(self.meta.timezone)
        slots=np.flatnonzero(self.times.astype("datetime64[D]")==np.datetime64(day))
        if not len(slots):
            raise ValueError("Choose a day from March 1 through June 27, 2012 in Los Angeles.")
        samples=[]
        for i in slots:
            clock_gap=bool(self.calendar[i,3])
            local=self.times[i].item()
            speed=float(self.speeds[i,column]) if self.mask[i,column] and not clock_gap else None
            samples.append(Observation(
                local_time=local.strftime('%H:%M'),
                timestamp=None if clock_gap else local.replace(tzinfo=zone).isoformat(),
                mph=speed,kmh=None if speed is None else speed*self.meta.kmh_per_mph,
                missing=speed is None,clock_gap=clock_gap))
        weekly=[]
        for n,name in enumerate(['Mon','Tue','Wed','Thu','Fri','Sat','Sun']):
            valid=(self.calendar[:,0]==n)&self.mask[:,column]
            speeds=self.speeds[valid,column]
            weekly.append(Weekday(weekday=name,observed=len(speeds),
                mean_mph=float(speeds.mean()) if len(speeds) else None))
        return History(sensor_id=sensor_id,day=day.isoformat(),timezone=self.meta.timezone,
            samples=samples,missing=sum(o.missing for o in samples),weekly=weekly)
