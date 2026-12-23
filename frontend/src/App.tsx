import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  RadioTower,
  ArrowDownUp,
  Boxes,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Database,
  GitFork,
  LayoutDashboard,
  MapPin,
  Maximize,
  Minimize,
  Navigation,
  Network,
  Route as RouteIcon,
  RotateCcw,
  Signpost,
  Timer,
  Waypoints,
} from 'lucide-react'
import type {
  Edge,
  Layers,
  TrafficNetwork,
  Sensor,
  Coverage,
  Results,
  Metadata,
  Mode,
  Page,
  Place,
  Point,
  Route,
  Selection,
  Side,
  Trace,
} from './types'
import { api, calculate, coordinates, snap, trace } from './services/api'
import { LayerOptions, NavigationMap } from './maps/NavigationMap'
import { LocationField } from './components/LocationField'
import { Summary } from './components/Summary'
import { History } from './components/History'
import { Sensors } from './pages/Sensors'
import { Visualizer } from './pages/Visualizer'
import { Information } from './pages/Information'

const pages = [
  ['Overview', LayoutDashboard],
  ['Live Navigation', Navigation],
  ['Road Network Explorer', Network],
  ['Traffic Sensor Explorer', RadioTower],
  ['Algorithm Visualizer', Activity],
  ['System Architecture', Boxes],
] as const
const defaults: Layers = {
  sensors: false,
  connections: false,
  monitored: false,
  roads: false,
  junctions: false,
  arrows: false,
  labels: false,
  route: true,
  tiles: false,
}
type Pair = Partial<Record<Side, Selection>>
type Network = { metadata: Metadata; places: Place[] }
const errorText = (e: unknown) =>
  e instanceof Error ? e.message : 'Could not reach the routing backend.'

function Logo() {
  return (
    <div className="logo">
      <svg width="38" height="40" viewBox="0 0 38 40" fill="none" aria-hidden="true">
        <path
          fill="#3b82f6"
          d="M19 1C9 1 2.5 8.4 2.5 17.2c0 9.1 9.4 17.1 15 21.1a2.6 2.6 0 0 0 3 0c5.6-4 15-12 15-21.1C35.5 8.4 29 1 19 1Z"
        />
        <path d="M16 8h6v6h6v6h-6v6h-6v-6h-6v-6h6Z" fill="white" />
      </svg>
      <span>
        ResQ<span>Route</span>
      </span>
    </div>
  )
}

export default function App() {
  const [page, setPage] = useState<Page>('Live Navigation')
  const [collapsed, collapse] = useState(false)
  const [full, fullscreen] = useState(false)
  const [network, setNetwork] = useState<Network>()
  const [locations, setLocations] = useState<Pair>({})
  const [mode, setMode] = useState<Mode>('distance')
  const [route, setRoute] = useState<Route>()
  const [focus, select] = useState<Edge>()
  const [history, setTrace] = useState<Trace>()
  const [frame, seek] = useState(0)
  const [layers, setLayers] = useState(defaults)
  const [active, activate] = useState<Side>()
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [traffic, setTraffic] = useState<TrafficNetwork>()
  const [trafficError, setTrafficError] = useState('')
  const [overviewVersion, resetOverview] = useState(0)
  const [selectedSensor, setSelected] = useState<Sensor>()
  const [retry, reload] = useState(0)
  const revision = useRef(0)
  const planner = page === 'Live Navigation',
    sensorView = page === 'Traffic Sensor Explorer',
    explorer = page === 'Road Network Explorer',
    visual = page === 'Algorithm Visualizer'
  const meta = network?.metadata
  const { origin, destination } = locations

  function invalidate() {
    revision.current++
    setBusy(false)
    setError('')
    setRoute(undefined)
    setTrace(undefined)
    select(undefined)
    seek(0)
  }
  async function run(pair: Pair, cost: Mode) {
    if (!pair.origin || !pair.destination) return
    const id = ++revision.current
    setBusy(true)
    setError('')
    select(undefined)
    activate(undefined)
    try {
      const result = await calculate(pair.origin.point, pair.destination.point, cost)
      if (id !== revision.current) return
      setRoute(result)
      setLocations({
        origin: { ...pair.origin, snap: result.origin },
        destination: { ...pair.destination, snap: result.destination },
      })
      setLayers((prev) => ({ ...prev, route: true }))
    } catch (e) {
      if (id === revision.current) {
        setError(errorText(e))
        setRoute(undefined)
      }
    } finally {
      if (id === revision.current) setBusy(false)
    }
  }
  useEffect(() => {
    const abort = new AbortController()
    const load = <T,>(path: string) => api<T>('/network/' + path, undefined, abort.signal)
    setError('')
    setBusy(true)
    Promise.all([load<Metadata>('metadata'), load<Place[]>('places')])
      .then(([metadata, places]) => {
        if (abort.signal.aborted) return
        setNetwork({ metadata, places })
        // A real, immediately inspectable default route, on the validated Los Angeles snapshot.
        const location = (name: string) => {
          const p = places.find((x) => x.name === name)
          if (p) return { point: { lat: p.lat, lon: p.lon }, name }
        }
        const pair = {
          origin: location('Hollywood'),
          destination: location('Los Angeles General Medical Center'),
        }
        if (metadata.region === 'Los Angeles, California' && pair.origin && pair.destination) {
          setLocations(pair)
          void run(pair, 'distance')
        } else setBusy(false)
      })
      .catch((e) => {
        if (!abort.signal.aborted) {
          setBusy(false)
          setError(errorText(e))
        }
      })
    return () => abort.abort()
  }, [retry])
  useEffect(() => {
    if (!meta || meta.region !== 'Los Angeles, California') return
    const abort = new AbortController()
    Promise.all([
      api<Results<Sensor>>('/sensors?limit=207', undefined, abort.signal),
      api<Coverage>('/network/coverage', undefined, abort.signal),
    ])
      .then(([result, coverage]) => {
        if (coverage.graph_version !== meta.graph_version || result.items.length !== coverage.sensors)
          throw new Error('Incomplete sensor mapping. Rebuild the current snapshot.')
        setTraffic({ sensors: result.items, coverage })
      })
      .catch((e) => {
        if (!abort.signal.aborted) setTrafficError(errorText(e))
      })
    return () => abort.abort()
  }, [meta])
  useEffect(() => {
    if (!visual || !route) return
    const abort = new AbortController()
    setTrace(undefined)
    seek(0)
    trace(route, abort.signal)
      .then((t) => {
        if (!abort.signal.aborted) setTrace(t)
      })
      .catch((e) => {
        if (!abort.signal.aborted) setError(errorText(e))
      })
    return () => abort.abort()
  }, [visual, route])
  useEffect(() => {
    const listener = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') {
        fullscreen(false)
        activate(undefined)
        select(undefined)
      }
    }
    window.addEventListener('keydown', listener)
    return () => window.removeEventListener('keydown', listener)
  }, [])
  function navigate(next: Page) {
    if (next === page) return
    setPage(next)
    setSelected(undefined)
    select(undefined)
    activate(undefined)
    setError('')
    setTrace(undefined)
    seek(0)
    setLayers((prev) => ({
      ...defaults,
      tiles: prev.tiles,
      sensors: next === 'Traffic Sensor Explorer',
      connections: next === 'Traffic Sensor Explorer',
      monitored: next === 'Traffic Sensor Explorer',
      route: next !== 'Traffic Sensor Explorer',
      roads: next === 'Road Network Explorer',
      junctions: next === 'Road Network Explorer',
    }))
  }
  async function choose(side: Side, point: Point, name: string) {
    const id = ++revision.current
    setBusy(true)
    setError('')
    try {
      const result = await snap(point)
      if (id !== revision.current) return
      invalidate()
      setLocations((prev) => ({ ...prev, [side]: { point, name, snap: result } }))
      activate(side === 'origin' && (!destination || !active) ? 'destination' : undefined)
    } catch (e) {
      if (id === revision.current) setError(errorText(e))
    } finally {
      if (id === revision.current) setBusy(false)
    }
  }
  const pick = (point: Point) => {
    const side = active || (!origin || destination ? 'origin' : 'destination')
    void choose(side, point, coordinates(point))
  }
  const field = (side: Side) => (
    <LocationField
      side={side}
      active={active === side}
      places={network?.places || []}
      selection={locations[side]}
      choose={(p, n) => void choose(side, p, n)}
      pick={() => activate(active === side ? undefined : side)}
    />
  )
  const toggle = (k: keyof Layers) => setLayers((prev) => ({ ...prev, [k]: !prev[k] }))
  function locateSensor(sensor: Sensor) {
    if (!sensorView) navigate('Traffic Sensor Explorer')
    setSelected({ ...sensor })
    setLayers((prev) => ({ ...prev, sensors: true }))
  }
  const currentSensor = selectedSensor ?? traffic?.sensors[0]
  const folded = collapsed || full
  return (
    <div className={'shell' + (folded ? ' folded' : '') + (full ? ' full' : '')}>
      <aside className="sidebar">
        <Logo />
        <nav>
          {pages.map(([name, Icon], i) => (
            <div key={name}>
              {(i === 0 || i === 5) && <div className="eyebrow">{i === 0 ? 'Workspace' : 'System'}</div>}
              <button
                className={page === name ? 'selected' : ''}
                aria-current={page === name ? 'page' : undefined}
                title={name}
                onClick={() => navigate(name)}
              >
                <Icon size={18} />
                <span>{name}</span>
              </button>
            </div>
          ))}
        </nav>
        <div className="side-bottom">
          {meta && (
            <section className="snapshot">
              <h4>
                <Database size={15} /> Road network
              </h4>
              <div>
                <GitFork size={14} />
                Junctions<b>{meta.node_count.toLocaleString()}</b>
              </div>
              <div>
                <Waypoints size={14} />
                Edges<b>{meta.edge_count.toLocaleString()}</b>
              </div>
            </section>
          )}
          <button
            className="collapse"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => collapse(!collapsed)}
          >
            {collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}
            <span>Collapse sidebar</span>
          </button>
        </div>
      </aside>
      <div className="main">
        <header>
          <span className="compact-brand">
            ResQ<span>Route</span>
          </span>
          <h1>{page}</h1>
          {meta && (
            <span className="region">
              <MapPin size={16} />
              {meta.region}
            </span>
          )}
          <span className="status">
            <i className={'dot ' + (meta ? 'green' : 'red')} />
            {meta ? 'Graph online' : busy ? 'Connecting' : 'Offline'}
          </span>
          <button
            className="icon"
            title={full ? 'Exit focus view' : 'Expand view'}
            onClick={() => fullscreen(!full)}
          >
            {full ? <Minimize /> : <Maximize />}
          </button>
        </header>
        {!network ? (
          <div className="center">
            {busy ? (
              'Loading the road network…'
            ) : (
              <>
                <p>{error}</p>
                <button className="primary" onClick={() => reload(retry + 1)}>
                  Retry
                </button>
              </>
            )}
          </div>
        ) : !planner && !visual && !explorer && !sensorView ? (
          <Information page={page} meta={network.metadata} navigate={navigate} />
        ) : (
          <div className="workspace">
            <NavigationMap
              {...network}
              {...locations}
              sensors={traffic?.sensors ?? []}
              selected={selectedSensor}
              sensorView={sensorView}
              overviewVersion={overviewVersion}
              onSensor={locateSensor}
              route={route}
              focus={focus}
              trace={visual ? history : undefined}
              frame={frame}
              layers={layers}
              toggle={toggle}
              explorer={explorer}
              onPick={planner ? pick : undefined}
              prompt={planner && active ? 'Click the map to set your ' + active : undefined}
            />
            <aside className="panel" key={page}>
              {sensorView &&
                (traffic && currentSensor ? (
                  <Sensors
                    network={traffic}
                    selected={currentSensor}
                    onSensor={locateSensor}
                    reset={() => {
                      setSelected(undefined)
                      resetOverview((v) => v + 1)
                    }}
                  >
                    <History sensorId={currentSensor.sensor_id} />
                  </Sensors>
                ) : (
                  <p className="panel-content">{trafficError || 'Loading METR-LA sensors…'}</p>
                ))}
              {planner && (
                <>
                  <section className="planner">
                    <div className="row">
                      <h2>
                        <Signpost size={19} />
                        Route planner
                      </h2>
                      <button
                        className="clear"
                        title="Clear route"
                        aria-label="Clear route"
                        onClick={() => {
                          invalidate()
                          setLocations({})
                          activate('origin')
                        }}
                      >
                        <RotateCcw size={14} />
                        Clear
                      </button>
                    </div>
                    <div className="fields">
                      {field('origin')}
                      <button
                        className="swap"
                        aria-label="Swap locations"
                        disabled={!origin && !destination}
                        onClick={() => {
                          invalidate()
                          setLocations({ origin: destination, destination: origin })
                          activate(undefined)
                        }}
                      >
                        <ArrowDownUp size={16} />
                      </button>
                      {field('destination')}
                    </div>
                    <div className="modes">
                      {(['distance', 'fastest'] as const).map((m) => (
                        <button
                          key={m}
                          aria-pressed={mode === m}
                          onClick={() => {
                            if (m !== mode) {
                              setMode(m)
                              invalidate()
                            }
                          }}
                        >
                          {m === 'distance' ? <RouteIcon size={16} /> : <Timer size={16} />}
                          {m === 'distance' ? 'Shortest' : 'Fastest'}
                        </button>
                      ))}
                    </div>
                    <button
                      className="primary calculate"
                      disabled={!origin || !destination || busy}
                      onClick={() => void run(locations, mode)}
                    >
                      <Navigation size={17} />
                      {busy ? 'Calculating…' : 'Calculate Route'}
                    </button>
                  </section>
                  {error && (
                    <p className="error" role="alert">
                      <CircleAlert size={17} />
                      {error}
                    </p>
                  )}
                  {route ? (
                    <Summary route={route} focus={focus} select={select} />
                  ) : (
                    <div className="hint">
                      <MapPin size={22} />
                      <p>
                        Pick two locations on the map, search local places, or enter latitude and
                        longitude.
                      </p>
                      <small>Times are estimates without live traffic.</small>
                    </div>
                  )}
                </>
              )}
              {explorer && (
                <div className="panel-content">
                  <h2>
                    <Network size={19} />
                    Map layers
                  </h2>
                  <LayerOptions layers={layers} toggle={toggle} />
                  <h3>Inspect the network</h3>
                  <p>
                    Select a junction or road on the map to inspect its OpenStreetMap data. Zoom in for
                    direction arrows and lengths.
                  </p>
                  <div className="trace-key">
                    <span>
                      <i className="dot blue" />
                      Two-way
                    </span>
                    <span>
                      <i className="dot amber" />
                      One-way
                    </span>
                  </div>
                  <button className="subtle" onClick={() => navigate('Algorithm Visualizer')}>
                    Visualize Dijkstra <ChevronRight size={16} />
                  </button>
                </div>
              )}
              {visual &&
                (error ? (
                  <p className="error">{error}</p>
                ) : history ? (
                  <Visualizer trace={history} frame={frame} seek={seek} />
                ) : (
                  <div className="panel-content">
                    {route ? (
                      'Loading Dijkstra trace…'
                    ) : (
                      <>
                        <p>Calculate a route to explore the search.</p>
                        <button className="primary" onClick={() => navigate('Live Navigation')}>
                          Plan route
                        </button>
                      </>
                    )}
                  </div>
                ))}
            </aside>
          </div>
        )}
      </div>
    </div>
  )
}
