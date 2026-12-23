import { LocateFixed, RadioTower, Scan } from 'lucide-react'
import type { ReactNode } from 'react'
import { Facts } from '../components/Details'
import type { Sensor, TrafficNetwork } from '../types'

type Props = {
  network: TrafficNetwork
  selected: Sensor
  onSensor: (s: Sensor) => void
  reset: () => void
  children?: ReactNode
}
export function Sensors({ network, selected: s, onSensor, reset, children }: Props) {
  const c = network.coverage
  return (
    <div className="sensor-panel">
      <section>
        <div className="row">
          <h2>
            <RadioTower size={18} />
            METR-LA
          </h2>
          <button className="clear" onClick={reset}>
            <Scan size={15} />
            All sensors
          </button>
        </div>
        <div className="breakdown">
          {(['matched', 'ambiguous', 'unresolved'] as const).map((state) => (
            <button
              key={state}
              className={state}
              title={'Inspect a ' + state + ' sensor'}
              disabled={!c[state]}
              onClick={() => onSensor(network.sensors.find((p) => p.status === state)!)}
            >
              <strong>{c[state]}</strong>
              <span>
                <i />
                {state}
              </span>
            </button>
          ))}
        </div>
        <div className="sensor-choices">
          <select
            aria-label="Traffic sensor"
            value={s.sensor_id}
            onChange={(e) => onSensor(network.sensors.find((p) => p.sensor_id === e.target.value)!)}
          >
            {(['matched', 'ambiguous', 'unresolved'] as const).map((status) => (
              <optgroup key={status} label={status.toUpperCase()}>
                {network.sensors
                  .filter((sensor) => sensor.status === status)
                  .map((sensor) => (
                    <option key={sensor.sensor_id} value={sensor.sensor_id}>
                      #{sensor.sensor_id} · {sensor.ref || sensor.name || sensor.highway}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
          <button className="square" title="Locate sensor" onClick={() => onSensor(s)}>
            <LocateFixed size={17} />
          </button>
        </div>
        <div className="row road-title">
          <h3>{s.name || s.ref || 'Unnamed ' + s.highway}</h3>
          <b className={'match-pill ' + s.status}>{s.status}</b>
        </div>
        <p>
          {s.distance_m?.toFixed(1) ?? '—'} m to road · {Math.round(100 * s.confidence)}% confidence
        </p>
        <p>
          Direction {s.direction_status}
          {s.status !== 'matched' ? ' · Excluded from coverage' : ''}
        </p>
        <details>
          <summary>{s.status === 'matched' ? 'Matched edge' : 'Review candidate'} details</summary>
          <Facts
            rows={[
              ['Sensor', s.sensor_id],
              ['Lat, lon', s.latitude + ', ' + s.longitude],
              ['Source', s.source ?? '—'],
              ['Destination', s.destination ?? '—'],
              ['Edge key', s.key ?? '—'],
              ['Class', s.highway],
              ['OSM way', s.osmid],
              ['Candidates', s.candidates],
            ]}
          />
          <p>Confidence is a heuristic score. These roads may have changed since 2012.</p>
        </details>
      </section>
      {children}
      <section className="coverage">
        <h3>Provisional road coverage</h3>
        <Facts
          rows={[
            [
              'Monitored edges',
              c.monitored_edges.toLocaleString() + ' / ' + c.total_edges.toLocaleString(),
            ],
            ['Edge share', c.edge_percent.toFixed(3) + '%'],
            ['Directed length', c.length_percent.toFixed(3) + '%'],
          ]}
        />
        <p>Teal highlights matched edges. All routes use static baseline speeds.</p>
      </section>
    </div>
  )
}
