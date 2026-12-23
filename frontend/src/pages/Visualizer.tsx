import { Pause, Play, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { Trace } from '../types'
import { distance, duration } from '../services/api'
import { Facts } from '../components/Details'

export function Visualizer({
  trace,
  frame,
  seek,
}: {
  trace: Trace
  frame: number
  seek: (frame: number) => void
}) {
  const [playing, play] = useState(false)
  const [speed, setSpeed] = useState(1)
  const total = trace.steps.length
  const step = trace.steps[frame - 1]
  const route = trace.route
  useEffect(() => {
    if (!playing) return
    if (frame === total) {
      play(false)
      return
    }
    const timer = window.setTimeout(
      () => seek(Math.min(total, frame + Math.max(1, Math.ceil((total / 350) * speed)))),
      45 / Math.min(1, speed),
    )
    return () => clearTimeout(timer)
  }, [frame, seek, playing, speed, total])
  return (
    <div className="panel-content">
      <h2>Dijkstra exploration</h2>
      <p>
        {route.mode === 'distance' ? 'Shortest distance' : 'Fastest estimated time'} ·{' '}
        {trace.sampled ? 'Sampled trace' : 'Full trace'}
      </p>
      <div className="playback">
        <button
          className="primary"
          onClick={() => {
            if (frame === total) seek(0)
            play(!playing)
          }}
        >
          {playing ? <Pause size={17} /> : <Play size={17} />}
          {playing ? 'Pause' : frame && frame < total ? 'Resume' : 'Start'}
        </button>
        <button
          className="square"
          title="Reset animation"
          onClick={() => {
            play(false)
            seek(0)
          }}
        >
          <RotateCcw size={17} />
        </button>
        <select value={speed} aria-label="Playback speed" onChange={(e) => setSpeed(+e.target.value)}>
          {[0.25, 0.5, 1, 2, 4, 8].map((s) => (
            <option value={s} key={s}>
              {s}×
            </option>
          ))}
        </select>
      </div>
      <input
        aria-label="Animation progress"
        type="range"
        min={0}
        max={total}
        value={frame}
        onChange={(e) => {
          play(false)
          seek(+e.target.value)
        }}
      />
      <div className="row">
        <small>
          Frame {frame} / {total}
        </small>
        <small>{Math.round((100 * frame) / total)}%</small>
      </div>
      <div className="trace-key">
        {['Unvisited', 'Frontier', 'Settled', 'Origin', 'Destination', 'Final route'].map((s, i) => (
          <span key={s}>
            <i
              className="dot"
              style={{
                background: ['#8897ac', '#fbbf24', '#38bdf8', '#3b82f6', '#ef4444', '#22c55e'][i],
              }}
            />
            {s}
          </span>
        ))}
      </div>
      <h3>Search statistics</h3>
      <Facts
        rows={[
          ['Visited nodes', step?.visited_nodes || 0],
          ['Edge relaxations', step?.edge_relaxations || 0],
          ['Final route nodes', route.node_ids.length],
          ['Road distance', distance(route.distance_meters)],
          ['Estimated time', duration(route.estimated_travel_time_seconds)],
          ['Algorithm runtime', route.stats.execution_ms.toFixed(3) + ' ms'],
        ]}
      />
      <p>
        {trace.sampled && 'Only a subset of nodes is drawn. '}Counts include all settled nodes and
        successful edge relaxations. Runtime excludes playback.
      </p>
    </div>
  )
}
