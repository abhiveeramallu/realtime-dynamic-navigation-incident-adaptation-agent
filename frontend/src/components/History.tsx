import { useEffect, useState } from 'react'
import { Pause, Play, RotateCcw } from 'lucide-react'
import type { DayProfile } from '../types'
import { api } from '../services/api'

const first = '2012-03-01'
const last = '2012-06-27'
const clock = (slot: number) =>
  [Math.floor(slot / 12), (slot % 12) * 5].map((n) => String(n).padStart(2, '0')).join(':')

function Profile({
  profile,
  slot,
  seek,
}: {
  profile: DayProfile
  slot: number
  seek: (t: number) => void
}) {
  const current = profile.samples[slot]
  const path = profile.samples
    .map(({ mph }, i) =>
      mph === null ? '' : (i === 0 || profile.samples[i - 1].missing ? 'M' : 'L') + i + ',' + (78 - mph),
    )
    .join(' ')
  return (
    <>
      <div className="reading">
        <time dateTime={current.timestamp ?? undefined}>{current.local_time}</time>
        {current.missing ? (
          <strong className="no-speed">{current.clock_gap ? 'DST gap' : 'Missing reading'}</strong>
        ) : (
          <>
            <strong>{current.mph?.toFixed(1)} mph</strong>
            <span>{current.kmh?.toFixed(1)} km/h</span>
          </>
        )}
      </div>
      <div className="daily">
        <div className="row">
          <h4>Daily speed · mph</h4>
          <small>{profile.missing} missing</small>
        </div>
        <svg
          viewBox="0 0 288 84"
          role="img"
          aria-label="Five-minute speeds in mph. Shaded gaps are missing readings."
          onClick={(event) => {
            const box = event.currentTarget.getBoundingClientRect()
            seek(Math.max(0, Math.min(287, Math.round(((event.clientX - box.left) / box.width) * 287))))
          }}
        >
          {[0, 20, 40, 60].map((v) => (
            <path key={v} stroke="#304258" strokeWidth=".7" d={'M0,' + (78 - v) + 'h288'} />
          ))}
          {profile.samples.map((o, i) =>
            o.missing ? <rect key={i} x={i} width="1" height="78" fill="#f59e0b" opacity=".25" /> : null,
          )}
          <path
            d={path}
            fill="none"
            stroke="#45d5c5"
            strokeWidth="1.65"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          <path d={'M' + slot + ' 1V78'} stroke="#bcd5ff" strokeDasharray="3 2" />
          {current.mph !== null && (
            <circle cx={slot} cy={78 - current.mph} r="3.2" fill="#fff" stroke="#147e72" />
          )}
        </svg>
        <div className="row ticks">
          {['00', '06', '12', '18', '24'].map((t) => (
            <span key={t}>{t}</span>
          ))}
        </div>
      </div>
      <input
        aria-label="Replay position"
        className="scrub"
        type="range"
        min="0"
        max="287"
        value={slot}
        aria-valuetext={current.local_time}
        onChange={(e) => seek(+e.target.value)}
      />
      <div className="row">
        <h4>Weekday averages · mph</h4>
        <small>Mar – Jun 2012</small>
      </div>
      <div className="week">
        {profile.weekly.map((d) => (
          <div key={d.weekday} title={d.observed.toLocaleString() + ' valid readings'}>
            <span>{d.mean_mph?.toFixed(1) ?? '—'}</span>
            <i style={{ height: ((d.mean_mph ?? 0) / 70) * 45 + 'px' }} />
            {d.weekday}
          </div>
        ))}
      </div>
      <p>
        Los Angeles local time inferred from the archive. Missing readings are excluded from averages.
      </p>
    </>
  )
}

export function History({ sensorId }: { sensorId: string }) {
  const [day, setDay] = useState(first)
  const [slot, setSlot] = useState(96)
  const [playing, play] = useState(false)
  const [result, setResult] = useState<DayProfile>()
  const [error, setError] = useState('')
  const profile = result?.sensor_id === sensorId && result.day === day ? result : undefined
  useEffect(() => {
    const controller = new AbortController()
    play(false)
    setError('')
    setResult(undefined)
    api<DayProfile>('/sensors/' + sensorId + '/history?day=' + day, undefined, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResult(data)
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(err.message)
      })
    return () => controller.abort()
  }, [day, sensorId])
  useEffect(() => {
    if (!profile || !playing) return
    const timer = window.setTimeout(() => {
      let next = slot + 1
      while (profile.samples[next]?.clock_gap) next++
      if (next >= profile.samples.length) {
        play(false)
        return
      }
      setSlot(next)
    }, 500)
    return () => window.clearTimeout(timer)
  }, [profile, playing, slot])
  function seek(i: number) {
    play(false)
    setSlot(i)
  }
  return (
    <section className="replay">
      <div className="row">
        <h3>Historical replay</h3>
        <small>Los Angeles · 2012</small>
      </div>
      <div className="clock">
        <input
          aria-label="Historical day"
          type="date"
          min={first}
          max={last}
          value={day}
          onChange={(e) => {
            if (e.target.value >= first && e.target.value <= last) setDay(e.target.value)
          }}
        />
        <select aria-label="Local time" value={slot} onChange={(e) => seek(+e.target.value)}>
          {Array.from({ length: 288 }, (_, i) => (
            <option key={i} value={i}>
              {clock(i)}
            </option>
          ))}
        </select>
        <button
          className="square"
          title={playing ? 'Pause replay' : 'Play day'}
          disabled={!profile}
          onClick={() => {
            if (!playing && slot === 287) setSlot(0)
            play(!playing)
          }}
        >
          {playing ? <Pause size={15} /> : <Play size={15} />}
        </button>
        <button className="square" title="Reset clock to midnight" onClick={() => seek(0)}>
          <RotateCcw size={14} />
        </button>
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : profile ? (
        <Profile profile={profile} slot={slot} seek={seek} />
      ) : (
        <p role="status">Loading observations…</p>
      )}
    </section>
  )
}
