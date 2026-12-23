import { coordinates, distance, roadName } from '../services/api'
import type { Edge, Junction } from '../types'

export function Facts({ rows }: { rows: [string, string | number][] }) {
  return (
    <dl className="facts">
      {rows.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

export function RoadInfo({ edge: e }: { edge: Edge }) {
  return (
    <article>
      <h3>{roadName(e)}</h3>
      <Facts
        rows={[
          ['Source', e.source],
          ['Destination', e.destination],
          ['Edge key', e.key],
          ['OSM way', String(e.osmid ?? 'Unknown')],
          ['Class', e.highway],
          [
            'METR-LA',
            e.monitored == null ? 'Unavailable' : e.monitored ? 'Provisional match' : 'Unmonitored',
          ],
          ['Direction', e.oneway ? 'One-way' : 'Two-way'],
          ['Length', distance(e.length_meters)],
          [
            'Speed',
            e.baseline_speed_kmph.toFixed(1) +
              ' km/h · ' +
              (e.speed_source === 'fallback' ? 'estimate' : 'limit'),
          ],
          ['Estimated time', e.baseline_travel_time_seconds.toFixed(1) + ' s'],
          ...Object.entries(e.access),
        ]}
      />
    </article>
  )
}

export function JunctionInfo({ node: n }: { node: Junction }) {
  return (
    <article>
      <h3>Junction {n.node_id}</h3>
      <Facts
        rows={[
          ['Lat, lon', coordinates(n)],
          ['Connected streets', n.street_count],
          ['Incoming', n.incoming],
          ['Outgoing', n.outgoing],
        ]}
      />
    </article>
  )
}
