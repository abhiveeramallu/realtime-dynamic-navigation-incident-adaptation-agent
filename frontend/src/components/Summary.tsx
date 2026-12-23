import { ArrowUpRight, ChevronRight, Clock3, GitFork, Route as RouteIcon, Timer } from 'lucide-react'
import { distance, duration, roadName } from '../services/api'
import { RoadInfo } from './Details'
import type { Edge, Route } from '../types'

export function Summary({
  route,
  focus,
  select,
}: {
  route: Route
  focus?: Edge
  select: (edge?: Edge) => void
}) {
  const estimates = route.edges.filter((edge) => edge.speed_source === 'fallback').length
  return (
    <>
      <section className="summary">
        <div className="row">
          <h2>Route summary</h2>
          <span className="badge">Dijkstra</span>
        </div>
        <div className="stats">
          <div title={route.distance_meters.toFixed(3) + ' m'}>
            <span>
              <RouteIcon />
              Distance
            </span>
            <b>{distance(route.distance_meters)}</b>
          </div>
          <div>
            <span>
              <Clock3 />
              Est. travel time
            </span>
            <b>{duration(route.estimated_travel_time_seconds)}</b>
          </div>
          <div>
            <span>
              <GitFork />
              Junctions
            </span>
            <b>{route.node_ids.length}</b>
          </div>
          <div>
            <span>
              <Timer />
              Execution
            </span>
            <b>{route.stats.execution_ms.toFixed(2)} ms</b>
          </div>
        </div>
        <p
          className="baseline-note"
          title={estimates + ' of ' + route.edges.length + ' segments use road-class estimates.'}
        >
          {route.edges.length
            ? estimates + ' of ' + route.edges.length + ' speeds estimated by class'
            : 'Same junction'}{' '}
          · No live traffic
        </p>
      </section>
      <section className="segments">
        <div className="row">
          <h2>Road segments</h2>
          <span className="count">{route.edges.length}</span>
        </div>
        {route.edges.length === 0 && <p>Both selections snap to the same junction.</p>}
        {route.edges.map((e, i) => (
          <div key={i} className={focus === e ? 'focused' : ''}>
            <button className="segment" onClick={() => select(focus === e ? undefined : e)}>
              <span className="seg-index">{i + 1}</span>
              <span className="seg-title">{roadName(e)}</span>
              <small>{distance(e.length_meters)}</small>
              {focus === e ? <ArrowUpRight size={14} /> : <ChevronRight size={14} />}
            </button>
            {focus === e && <RoadInfo edge={e} />}
          </div>
        ))}
      </section>
    </>
  )
}
