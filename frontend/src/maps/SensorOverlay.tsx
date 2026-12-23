import { useEffect, useState } from 'react'
import { CircleMarker, Polyline, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { latLng } from '../services/api'
import type { Layers, Sensor, XY } from '../types'

export const statusColors = { matched: '#2dd4bf', ambiguous: '#fbbf24', unresolved: '#fb7185' }
export type SensorMapProps = {
  sensors: Sensor[]
  selected?: Sensor
  onSensor: (sensor: Sensor) => void
  sensorView: boolean
}
export function SensorOverlay({
  sensors,
  selected,
  onSensor,
  layers,
}: SensorMapProps & { layers: Layers }) {
  const map = useMap()
  const [zoom, change] = useState(map.getZoom())
  useMapEvents({ zoomend: () => change(map.getZoom()) })
  useEffect(() => {
    if (selected)
      map.setView([selected.latitude, selected.longitude], Math.max(map.getZoom(), 17), {
        animate: false,
      })
  }, [map, selected])
  const unique = new Set<string>()
  return (
    <>
      {sensors.map((s) => {
        const id = [s.source, s.destination, s.key].join('/')
        const current = selected?.sensor_id === s.sensor_id
        if (!s.geometry || (!current && (!layers.monitored || s.status !== 'matched' || unique.has(id))))
          return null
        if (current && !layers.monitored && !layers.connections) return null
        unique.add(id)
        return (
          <Polyline
            key={s.sensor_id}
            positions={s.geometry.coordinates.map(latLng)}
            smoothFactor={0}
            interactive={false}
            color={current ? '#fef08a' : '#16c5c0'}
            opacity={current ? 1 : 0.84}
            weight={current ? 7 : 4}
            dashArray={s.status !== 'matched' ? '6 6' : undefined}
          />
        )
      })}
      {layers.connections &&
        sensors.map(
          (s) =>
            s.road_lat !== null &&
            s.road_lon !== null && (
              <Polyline
                key={s.sensor_id}
                positions={[
                  [s.latitude, s.longitude],
                  [s.road_lat, s.road_lon],
                ]}
                weight={2}
                dashArray="3 3"
                color={s.status === 'matched' ? '#fff' : statusColors[s.status]}
                interactive={false}
              />
            ),
        )}
      {layers.sensors &&
        sensors.map((s) => {
          const current = selected?.sensor_id === s.sensor_id
          const position: XY = [s.latitude, s.longitude]
          return (
            <CircleMarker
              center={position}
              key={s.sensor_id + '/' + (zoom >= 15) + '/' + current}
              radius={current ? 8 : zoom >= 14 ? 6 : 4.6}
              color={current ? '#fff' : '#071321'}
              weight={current ? 2.8 : 1.5}
              fillOpacity={1}
              fillColor={statusColors[s.status]}
              bubblingMouseEvents={false}
              eventHandlers={{ click: () => onSensor(s) }}
            >
              <Tooltip
                className="sensor-label"
                direction="top"
                offset={[0, -7]}
                permanent={current || zoom >= 15}
              >
                {s.sensor_id}
                {current ? ' · ' + s.status : ''}
              </Tooltip>
            </CircleMarker>
          )
        })}
    </>
  )
}
