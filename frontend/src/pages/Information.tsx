import { ArrowDown, ArrowRight, Database, MapPinned, Network, Route, Workflow } from 'lucide-react'
import type { Metadata, Page } from '../types'
import { Facts } from '../components/Details'

export function Information({
  meta,
  page,
  navigate,
}: {
  meta: Metadata
  page: Page
  navigate: (p: Page) => void
}) {
  return (
    <section className="info-page">
      {page === 'Overview' ? (
        <>
          <span className="eyebrow">ResQRoute · Los Angeles</span>
          <h1>Emergency route planning</h1>
          <p>
            Explore the road network of {meta.region}. Compare the shortest drive with an estimated
            fastest route, then follow Dijkstra’s search junction by junction.
          </p>
          <button className="primary" onClick={() => navigate('Live Navigation')}>
            Open navigation <ArrowRight size={17} />
          </button>
          <h2>Historical traffic</h2>
          <p>Inspect METR-LA freeway readings from March through June 2012. Matches to current roads are provisional. Replay never changes routing costs.</p>
          <button className="primary" onClick={() => navigate('Traffic Sensor Explorer')}>Explore sensors <ArrowRight size={17} /></button>
          <h2>Road network snapshot</h2>
          <Facts
            rows={[
              ['Source', meta.source],
              ['Downloaded', new Date(meta.download_date).toLocaleString()],
              ['Version', meta.graph_version],
              ['Junctions', meta.node_count.toLocaleString()],
              ['Directed edges', meta.edge_count.toLocaleString()],
              ['Bounds (W, S, E, N)', meta.bbox.join(', ')],
              ['Nearest junction limit', meta.max_snap_m + ' m'],
            ]}
          />
          <p>
            This research baseline excludes live traffic, incidents and turn restrictions. It is
            unsuitable for operational dispatch.
          </p>
        </>
      ) : (
        <>
          <h1>How a route is calculated</h1>
          {[
            [
              Database,
              'OpenStreetMap → OSMnx',
              'A preparation script filters drivable ways, simplifies shape points and saves a directed multigraph, place index and GeoJSON map.',
            ],
            [
              Network,
              'GraphML → NetworkX',
              'FastAPI loads the validated snapshot and indexes road and junction geometries with GeoPandas.',
            ],
            [
              MapPinned,
              'Selections → junctions',
              'OSMnx snaps each coordinate to the nearest node. The offset is displayed separately from driving distance.',
            ],
            [
              Workflow,
              'Edge costs → Dijkstra',
              'The priority queue evaluates every outgoing edge key using meters or estimated seconds. The optional trace records the search for playback.',
            ],
            [
              Route,
              'GeoJSON → Leaflet',
              'The API joins selected road geometries in order. Leaflet displays the exact path on the map.',
            ],
            [
              Database,
              'METR-LA → Sensor Explorer',
              'Sensor IDs link the archive to its own weighted graph. Projected geometry links each sensor to road candidates for review. Direction is unverified and replay stays separate from routing.',
            ],
          ].map(([Icon, title, body], i) => (
            <div key={i} className="stage">
              <Icon />
              <div>
                <h2>{String(title)}</h2>
                <p>{String(body)}</p>
                {i < 5 && <ArrowDown size={17} />}
              </div>
            </div>
          ))}
        </>
      )}
    </section>
  )
}
