import L from 'leaflet'
import { useEffect, useState } from 'react'
import {
  MapContainer,
  Marker,
  Polyline,
  Popup,
  ScaleControl,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet'
import { ChevronDown, Focus, Layers3, Minus, Plus, Scan } from 'lucide-react'
import { localTiles } from './LocalTiles'
import { SensorOverlay, type SensorMapProps } from './SensorOverlay'
import { api, coordinates, latLng } from '../services/api'
import { GraphOverlay } from './GraphOverlay'
import { TraceOverlay } from './TraceOverlay'
import type {
  Edge,
  Layers,
  MapData,
  Metadata,
  Place,
  Point,
  Route,
  Selection,
  Side,
  Trace,
  XY,
} from '../types'
import { RoadInfo } from '../components/Details'

const stopped = new WeakSet<HTMLDivElement>()
function stop(el: HTMLDivElement | null) {
  if (el && !stopped.has(el)) {
    L.DomEvent.disableClickPropagation(el)
    L.DomEvent.disableScrollPropagation(el)
    stopped.add(el)
  }
}

export const layerNames: Record<keyof Layers, string> = {
  roads: 'Road network',
  junctions: 'Junction nodes',
  arrows: 'Directed edges',
  labels: 'Distance labels',
  route: 'Selected route',
  sensors: 'Traffic sensors',
  connections: 'Sensor connections',
  monitored: 'Monitored edges',
  tiles: 'Online street map',
}
const tileURL = import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const attribution = import.meta.env.VITE_TILE_ATTRIBUTION || ''

type Props = SensorMapProps & {
  overviewVersion: number
  metadata: Metadata
  places: Place[]
  route?: Route
  focus?: Edge
  origin?: Selection
  destination?: Selection
  layers: Layers
  toggle: (key: keyof Layers) => void
  onPick?: (p: Point) => void
  trace?: Trace
  frame: number
  prompt?: string
  explorer: boolean
}

function LocalLayer({ places }: { places: Place[] }) {
  const map = useMap()
  const [error, setError] = useState(false)
  useEffect(() => {
    let abort = new AbortController()
    let tiles: L.GridLayer | undefined
    async function update() {
      abort.abort()
      const request = new AbortController()
      abort = request
      const bounds = map.getBounds().pad(0.08)
      try {
        const data = await api<MapData>(
          '/network/map.geojson?bbox=' + bounds.toBBoxString() + '&zoom=' + Math.round(map.getZoom()),
          undefined,
          request.signal,
        )
        if (request.signal.aborted) return
        const next = localTiles(
          data,
          places.filter((p) => p.kind !== 'road' && bounds.contains([p.lat, p.lon])),
        ).addTo(map)
        tiles?.remove()
        tiles = next
        setError(false)
      } catch {
        if (!request.signal.aborted) setError(true)
      }
    }
    map.on('moveend', update)
    void update()
    return () => {
      abort.abort()
      map.off('moveend', update)
      tiles?.remove()
    }
  }, [map, places])
  return error ? <div className="map-notice">Map unavailable. Move the map to retry.</div> : null
}

function Endpoint({ selection, side }: { selection: Selection; side: Side }) {
  const { snap, point, name } = selection
  const { lat, lon } = snap?.snapped || point
  const letter = side === 'origin' ? 'A' : 'B'
  return (
    <Marker
      position={[lat, lon]}
      title={name}
      zIndexOffset={500}
      bubblingMouseEvents={false}
      icon={L.divIcon({
        className: 'pin ' + side,
        html: '<span>' + letter + '</span>',
        iconSize: [36, 36],
        iconAnchor: [18, 40],
        popupAnchor: [0, -38],
      })}
    >
      <Popup>
        <strong>{name}</strong>
        <p>Selected · {coordinates(point)}</p>
        {snap && (
          <>
            Junction {snap.node_id}
            <br />
            {coordinates(snap.snapped)}
            <br />
            {snap.distance_meters.toFixed(1)} m from selection
          </>
        )}
      </Popup>
    </Marker>
  )
}

export function LayerOptions({ layers, toggle }: Pick<Props, 'layers' | 'toggle'>) {
  return (
    <div className="layer-list">
      {(Object.keys(layers) as (keyof Layers)[]).map((key) => (
        <label key={key}>
          {layerNames[key]}
          <input type="checkbox" checked={layers[key]} onChange={() => toggle(key)} />
        </label>
      ))}
    </div>
  )
}

function MapContent(p: Props) {
  const { route, layers, trace, focus, onPick } = p
  const [menu, showMenu] = useState(false)
  const [notice, setNotice] = useState('')
  const [zoom, setZoom] = useState(14)
  const map = useMapEvents({
    click: (e) => {
      showMenu(false)
      onPick?.({ lat: e.latlng.lat, lon: e.latlng.lng })
    },
    zoomend: () => setZoom(map.getZoom()),
  })
  const [w, s, e, n] = p.metadata.bbox
  const region = L.latLngBounds([s, w], [n, e])
  const fit = () => {
    if (p.sensorView) map.fitBounds(region, { padding: [18, 18], animate: false })
    else if (focus)
      map.fitBounds(focus.geometry.coordinates.map(latLng), { padding: [75, 75], maxZoom: 18 })
    else if (trace)
      map.fitBounds(Object.values(trace.positions).map(latLng), { padding: [44, 52], maxZoom: 16 })
    else if (route)
      map.fitBounds(route.geometry.coordinates.map(latLng), {
        padding: [Math.min(map.getSize().x * 0.2, 85), Math.min(map.getSize().y * 0.18, 100)],
        maxZoom: 16.5,
      })
    else map.fitBounds(region, { padding: [12, 12] })
  }
  useEffect(() => {
    map.setMaxBounds(region.pad(0.35))
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map])
  useEffect(() => {
    if (p.sensorView && p.selected) return
    if (trace || focus || route || p.sensorView) fit()
    else if (!p.origin && !p.destination) map.fitBounds(region, { padding: [12, 12] })
  }, [map, route, focus, trace, p.sensorView, p.overviewVersion, p.selected])
  useEffect(() => {
    if (p.explorer && map.getZoom() < 15) map.setZoom(15)
    showMenu(false)
  }, [map, p.explorer])
  useEffect(() => {
    if (p.sensorView) return
    if (!route && p.origin && p.destination) {
      const points = [p.origin, p.destination].map((v) => [v.point.lat, v.point.lon] as XY)
      if (points.some((point) => !map.getBounds().contains(point)))
        map.fitBounds(points, { padding: [65, 65], maxZoom: 16 })
    } else if (!route) {
      const point = (p.origin || p.destination)?.point
      if (point && !map.getBounds().contains([point.lat, point.lon])) map.panTo([point.lat, point.lon])
    }
  }, [p.origin, p.destination, route, map])
  const positions = route?.geometry.coordinates.map(latLng)
  const finished = !trace || p.frame >= trace.steps.length

  return (
    <>
      {layers.tiles ? (
        <TileLayer url={tileURL} attribution={attribution} maxZoom={19} />
      ) : (
        <LocalLayer places={p.places} />
      )}
      <ScaleControl imperial={false} />
      <GraphOverlay layers={layers} notify={setNotice} />
      {trace && <TraceOverlay trace={trace} frame={p.frame} />}
      {positions && finished && layers.route && (
        <>
          <Polyline
            positions={positions}
            color="#061b21"
            weight={10}
            opacity={0.88}
            smoothFactor={0}
            interactive={false}
          />
          <Polyline
            positions={positions}
            color="#22d879"
            weight={5.5}
            opacity={1}
            smoothFactor={0}
            interactive={false}
          />
          {!p.explorer &&
            route?.edges.map((edge, i) => (
              <Polyline
                key={route.route_id + i}
                positions={edge.geometry.coordinates.map(latLng)}
                weight={13}
                opacity={0}
                smoothFactor={0}
                bubblingMouseEvents={false}
              >
                <Popup minWidth={240}>
                  <RoadInfo edge={edge} />
                </Popup>
              </Polyline>
            ))}
        </>
      )}
      {focus && (
        <Polyline
          positions={focus.geometry.coordinates.map(latLng)}
          color="#fbbf24"
          weight={7}
          smoothFactor={0}
          interactive={false}
        />
      )}
      {(layers.sensors || layers.monitored || layers.connections) && <SensorOverlay {...p} />}
      {p.sensorView && !p.selected && (
        <div className="map-key sensor-key">
          <span>
            <i className="dot" style={{ background: '#2dd4bf' }} />
            Matched
          </span>
          <span>
            <i className="dot amber" />
            Ambiguous
          </span>
          <span>
            <i className="dot red" />
            Unresolved
          </span>
        </div>
      )}
      {p.origin && (!p.sensorView || layers.route) && <Endpoint side="origin" selection={p.origin} />}
      {p.destination && (!p.sensorView || layers.route) && (
        <Endpoint side="destination" selection={p.destination} />
      )}
      {!p.explorer && (
        <div ref={stop} className="map-tools">
          <button className="map-btn layers-btn" onClick={() => showMenu(!menu)}>
            <Layers3 size={17} /> Layers <ChevronDown size={14} />
          </button>
          {menu && <LayerOptions {...p} />}
        </div>
      )}
      <div className="zoom" ref={stop}>
        <div>
          <button title="Zoom in" onClick={() => map.zoomIn()}>
            <Plus />
          </button>
          <button title="Zoom out" onClick={() => map.zoomOut()}>
            <Minus />
          </button>
        </div>
        <button title="Fit route" onClick={fit}>
          <Focus />
        </button>
        <button title="Show coverage area" onClick={() => map.fitBounds(region)}>
          <Scan />
        </button>
      </div>
      {(notice || p.prompt) && <div className="map-notice">{p.prompt || notice}</div>}
      <div ref={stop} className="attribution">
        {p.explorer && 'Zoom ' + zoom + ' · '}
        <a href="https://leafletjs.com/">Leaflet</a> · ©{' '}
        <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
        {layers.tiles && attribution && <> · {attribution}</>}
      </div>
      {!trace && !p.explorer && !p.sensorView && (
        <div className="map-key" ref={stop}>
          <span>
            <i className="dot blue" />
            Origin
          </span>
          <span>
            <i className="dot red" />
            Destination
          </span>
          {route && layers.route && (
            <span>
              <i className="stroke" />
              Route
            </span>
          )}
        </div>
      )}
    </>
  )
}

export function NavigationMap(props: Props) {
  const [w, s, e, n] = props.metadata.bbox
  return (
    <section
      className={'map-wrap' + (props.onPick ? ' pickable' : '')}
      aria-label="Interactive road map"
    >
      <MapContainer
        center={[(s + n) / 2, (e + w) / 2]}
        zoom={11}
        minZoom={9}
        maxZoom={19}
        zoomSnap={0.25}
        zoomControl={false}
        attributionControl={false}
        preferCanvas
      >
        <MapContent {...props} />
      </MapContainer>
    </section>
  )
}
