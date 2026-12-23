import { useRef, useState } from 'react'
import { ChevronDown, Crosshair, MapPin, LocateFixed } from 'lucide-react'
import type { Place, Point, Selection, Side } from '../types'
import { coordinates } from '../services/api'

export function parseCoordinates(value: string): Point | null {
  const pair = value.trim().match(/^([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/)
  if (!pair || Math.abs(+pair[1]) > 90 || Math.abs(+pair[2]) > 180) return null
  return { lat: +pair[1], lon: +pair[2] }
}

type Props = {
  side: Side
  selection?: Selection
  active: boolean
  places: Place[]
  choose: (p: Point, name: string) => void
  pick: () => void
}

export function LocationField({ side, selection, active, places, choose, pick }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [query, edit] = useState<string | null>(null)
  const [open, expand] = useState(false)
  const title = side === 'origin' ? 'Origin' : 'Destination'
  const snap = selection?.snap
  const point = query && parseCoordinates(query)
  const term = query?.trim().toLowerCase() ?? ''
  const matches = places
    .filter(
      (p) =>
        p.name.toLowerCase().includes(term) ||
        (term === 'cmc' && p.name.includes('Christian Medical College')),
    )
    .sort((a, b) => +b.name.toLowerCase().startsWith(term) - +a.name.toLowerCase().startsWith(term))
    .slice(0, 6)
  const commit = (p: Point, name: string) => {
    input.current?.blur()
    edit(null)
    choose({ lat: p.lat, lon: p.lon }, name)
  }
  return (
    <div className={'field ' + side + (active ? ' selecting' : '')}>
      <label htmlFor={side}>{title}</label>
      <div className="input-box">
        {side === 'origin' ? <LocateFixed size={18} /> : <MapPin size={18} />}
        <input
          ref={input}
          id={side}
          placeholder="Search or enter lat, lon"
          autoComplete="off"
          value={query ?? selection?.name ?? ''}
          title={selection?.name}
          onFocus={(e) => {
            edit(e.currentTarget.value)
            e.currentTarget.select()
          }}
          onChange={(e) => edit(e.target.value)}
          onBlur={() => edit(null)}
          onKeyDown={(e) => {
            if (e.key === 'Escape') e.currentTarget.blur()
            if (e.key === 'Enter' && (point || matches.length)) {
              if (point) commit(point, coordinates(point))
              else commit(matches[0], matches[0].name)
              e.currentTarget.blur()
            }
          }}
        />
        <button className="icon" title={'Pick ' + side + ' on map'} aria-pressed={active} onClick={pick}>
          <Crosshair size={17} />
        </button>
        {query !== null && (
          <div className="results" onMouseDown={(e) => e.preventDefault()}>
            {point ? (
              <button onClick={() => commit(point, coordinates(point))}>Use {coordinates(point)}</button>
            ) : matches.length ? (
              matches.map((p) => (
                <button key={p.name} onClick={() => commit(p, p.name)}>
                  {p.name}
                  <small>{p.kind.replace('_', ' ')}</small>
                </button>
              ))
            ) : (
              <p>
                {/^[+\d-]/.test(term)
                  ? 'Enter valid latitude, longitude.'
                  : 'No local matches. Try selecting on the map.'}
              </p>
            )}
          </div>
        )}
      </div>
      {snap && (
        <button className="snap" aria-expanded={open} onClick={() => expand(!open)}>
          Snapped {snap.distance_meters.toFixed(1)} m <ChevronDown size={12} />
        </button>
      )}
      {snap && open && (
        <div className="snap-details">
          Selected · {coordinates(snap.original)}
          <br />
          Snapped · {coordinates(snap.snapped)}
          <br />
          Node {snap.node_id}
        </div>
      )}
    </div>
  )
}
