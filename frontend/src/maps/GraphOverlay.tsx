import L from 'leaflet'
import { useEffect, useState } from 'react'
import { Popup, useMap, useMapEvents } from 'react-leaflet'
import { api, latLng } from '../services/api'
import { JunctionInfo, RoadInfo } from '../components/Details'
import type { Edge, Junction, Layers, Results, XY } from '../types'

type Hit = { point: L.LatLng; junction: Junction } | { point: L.LatLng; edge: Edge; reverse?: Edge }

function lineLabel(
  map: L.Map,
  group: L.LayerGroup,
  e: Edge,
  points: XY[],
  arrows: boolean,
  labels: boolean,
  occupied: L.Bounds[],
) {
  const line = points.map((p) => map.latLngToLayerPoint(p))
  let longest = 0,
    first = line[0],
    last = line[1]
  for (let i = 1; i < line.length; i++) {
    const length = line[i - 1].distanceTo(line[i])
    if (length > longest) {
      longest = length
      first = line[i - 1]
      last = line[i]
    }
  }
  if (longest < (e.oneway ? 24 : 43)) return
  const angle = Math.atan2(last.y - first.y, last.x - first.x)
  const at = (n: number) => map.layerPointToLatLng(first.multiplyBy(1 - n).add(last.multiplyBy(n)))
  function free(n: number, w: number, h: number) {
    const center = map.latLngToLayerPoint(at(n))
    const margin = L.point(w, h)
    const rect = L.bounds(center.subtract(margin), center.add(margin))
    if (occupied.some((prev) => prev.intersects(rect))) return false
    occupied.push(rect)
    return true
  }
  if (labels && longest > 55 && (e.oneway || e.source < e.destination) && free(0.5, 28, 12)) {
    L.marker(at(0.5), {
      interactive: false,
      keyboard: false,
      icon: L.divIcon({
        className: 'meters',
        iconSize: [48, 18],
        html: Math.round(e.length_meters) + ' m',
      }),
    }).addTo(group)
  }
  const along = e.oneway && !labels ? 0.5 : 0.75
  if (arrows && free(along, 7, 7)) {
    L.marker(at(along), {
      interactive: false,
      keyboard: false,
      icon: L.divIcon({
        className: 'direction',
        iconSize: [12, 12],
        html: '<b style="transform:rotate(' + angle + 'rad)">➤</b>',
      }),
    }).addTo(group)
  }
}

export function GraphOverlay({ layers, notify }: { layers: Layers; notify: (s: string) => void }) {
  const map = useMap()
  const [hit, setHit] = useState<Hit>()
  const [revision, refresh] = useState(0)
  useMapEvents({ moveend: () => refresh((i) => i + 1) })
  const { roads, arrows, labels, junctions } = layers
  useEffect(() => {
    setHit(undefined)
  }, [roads, arrows, labels, junctions])
  useEffect(() => {
    const controller = new AbortController()
    const group = L.layerGroup().addTo(map)
    const zoom = map.getZoom()
    const box = map.getBounds().toBBoxString()
    const edgesOn = roads || arrows || labels
    const message =
      zoom < 14 && (edgesOn || junctions)
        ? 'Zoom to level 14 to see the road graph'
        : zoom < 16 && (arrows || labels)
          ? 'Zoom to level 16 for arrows and lengths'
          : ''
    notify(zoom >= 14 && (edgesOn || junctions) ? 'Loading road graph…' : message)
    async function load() {
      if (zoom < 14 || !(edgesOn || junctions)) return
      const get = <T,>(kind: string) =>
        api<Results<T>>('/network/' + kind + '?limit=4000&bbox=' + box, undefined, controller.signal)
      const [edges, nodes] = await Promise.all([
        edgesOn ? get<Edge>('edges') : undefined,
        junctions ? get<Junction>('nodes') : undefined,
      ])
      if (controller.signal.aborted) return
      notify(message)
      if ((edges && edges.items.length < edges.total) || (nodes && nodes.items.length < nodes.total))
        notify('Partial graph · Zoom in to see all features')
      // Parallel keys are local to a directed node pair. Its reverse can have a different key.
      const directions = new Map<string, Edge[]>()
      for (const e of edges?.items ?? []) {
        const pair = [e.source, e.destination].join()
        const arcs = directions.get(pair) ?? []
        arcs.push(e)
        directions.set(pair, arcs)
      }
      function opposite(e: Edge) {
        if (e.oneway) return
        const path = e.geometry.coordinates
        return directions.get([e.destination, e.source].join())?.find((candidate) => {
          const other = candidate.geometry.coordinates
          return (
            candidate !== e &&
            !candidate.oneway &&
            other.length === path.length &&
            path.every(([x, y], i) => {
              const [lon, lat] = other[path.length - i - 1]
              return x === lon && y === lat
            })
          )
        })
      }
      const occupied: L.Bounds[] = []
      edges?.items.forEach((e) => {
        const points = e.geometry.coordinates.map(latLng)
        const path = L.polyline(points, {
          color: e.oneway ? '#f7b555' : '#4da5fc',
          weight: zoom >= 16 ? 4 : 2.1,
          opacity: 0.8,
          bubblingMouseEvents: false,
          smoothFactor: 0,
        })
        path.on('click', (ev) =>
          setHit({
            point: ev.latlng,
            edge: e,
            reverse: opposite(e),
          }),
        )
        path.addTo(group)
        if (zoom >= 16 && (arrows || labels)) lineLabel(map, group, e, points, arrows, labels, occupied)
      })
      nodes?.items.forEach((junction) =>
        L.circleMarker([junction.lat, junction.lon], {
          radius: zoom >= 16 ? 5 : 3.2,
          color: '#143453',
          weight: 1.5,
          fillColor: '#bce6ff',
          fillOpacity: 1,
          bubblingMouseEvents: false,
        })
          .on('click', (ev) => setHit({ point: ev.latlng, junction }))
          .addTo(group),
      )
    }
    load().catch((e) => {
      if (!controller.signal.aborted) notify(e.message)
    })
    return () => {
      controller.abort()
      group.remove()
    }
  }, [map, revision, roads, arrows, labels, junctions, notify])
  if (!hit) return null
  return (
    <Popup
      key={hit.point.toString()}
      position={hit.point}
      minWidth={240}
      maxHeight={Math.max(120, map.getSize().y - 100)}
      autoPanPadding={[20, 25]}
    >
      {'junction' in hit ? (
        <JunctionInfo node={hit.junction} />
      ) : (
        <>
          <RoadInfo edge={hit.edge} />
          {hit.reverse && (
            <button
              className="subtle"
              onClick={() => setHit({ point: hit.point, edge: hit.reverse!, reverse: hit.edge })}
            >
              Inspect reverse edge
            </button>
          )}
        </>
      )}
    </Popup>
  )
}
