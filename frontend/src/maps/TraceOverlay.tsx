import L from 'leaflet'
import { useEffect, useRef } from 'react'
import { useMap } from 'react-leaflet'
import { latLng } from '../services/api'
import type { Trace } from '../types'

export function TraceOverlay({ trace, frame }: { trace: Trace; frame: number }) {
  const map = useMap()
  const markers = useRef(new Map<number, L.CircleMarker>())
  const current = useRef(0)
  useEffect(() => {
    const group = L.layerGroup().addTo(map)
    const nodes = markers.current
    for (const [id, xy] of Object.entries(trace.positions)) {
      nodes.set(
        Number(id),
        L.circleMarker(latLng(xy), {
          radius: 3,
          weight: 1,
          color: '#162337',
          fillColor: '#8897ac',
          fillOpacity: 0.78,
          interactive: false,
        }).addTo(group),
      )
    }
    current.current = 0
    return () => {
      group.remove()
      nodes.clear()
    }
  }, [map, trace])
  useEffect(() => {
    if (current.current > frame) {
      markers.current.forEach((m) => m.setStyle({ fillColor: '#8897ac' }))
      current.current = 0
    }
    for (; current.current < frame; current.current++) {
      const s = trace.steps[current.current]
      s.discovered.forEach((n) => markers.current.get(n)?.setStyle({ fillColor: '#fbbf24' }))
      markers.current.get(s.settled)?.setStyle({ fillColor: '#38bdf8' })
    }
  }, [frame, trace])
  return null
}
