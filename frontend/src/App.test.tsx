import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { parseCoordinates } from './components/LocationField'
import { Visualizer } from './pages/Visualizer'
import { latLng } from './services/api'
import type { Point, Trace } from './types'

// Isolate the Leaflet canvas in jsdom. Exercise the real planner, HTTP client and playback controls.
vi.mock('./maps/NavigationMap', () => ({
  NavigationMap: ({ onPick }: { onPick?: (p: Point) => void }) => (
    <button onClick={() => onPick?.({ lat: 34.098, lon: -118.3295 })}>Pick point</button>
  ),
  LayerOptions: () => null,
}))

const a = { lat: 34.098, lon: -118.3295 }
const b = { lat: 34.0594, lon: -118.2092 }
const selection = (p: Point) => ({
  original: p,
  snapped: p,
  node_id: p.lat === a.lat ? 1 : 2,
  distance_meters: 0,
})
const route = {
  origin: selection(a),
  destination: selection(b),
  mode: 'distance',
  node_ids: [1, 2],
  edges: [],
  stats: { execution_ms: 1.23, route_nodes: 2, visited_nodes: 2, edge_relaxations: 1 },
  distance_meters: 1234,
  estimated_travel_time_seconds: 65,
  route_id: 'example',
  graph_version: 'fixture',
  geometry: {
    type: 'LineString',
    coordinates: [
      [a.lon, a.lat],
      [b.lon, b.lat],
    ],
  },
} as Trace['route']
const playback: Trace = {
  route,
  sampled: false,
  positions: { 1: [a.lon, a.lat], 2: [b.lon, b.lat] },
  steps: [
    { settled: 1, discovered: [2], visited_nodes: 1, edge_relaxations: 1 },
    { settled: 2, discovered: [], visited_nodes: 2, edge_relaxations: 1 },
  ],
}

function mockNetwork() {
  const fetchMock = vi.fn(async (url: string, init: RequestInit) => {
    const body = init.body && JSON.parse(String(init.body))
    const json = (v: unknown, status = 200) => new Response(JSON.stringify(v), { status })
    if (url.endsWith('metadata')) return json({ region: 'Test', node_count: 2, edge_count: 1 })
    if (url.endsWith('places')) return json([{ ...b, name: 'LA General Hospital', kind: 'fort' }])
    if (url.endsWith('map.geojson')) return json({ features: [] })
    if (url.endsWith('snap'))
      return body.lat === 0 ? json({ detail: 'Too far from the network' }, 422) : json(selection(body))
    if (url.endsWith('calculate')) return json({ ...route, mode: body.mode })
    if (url.endsWith('trace')) return json(playback)
    throw new Error('Unexpected API request ' + url)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('selection and routing', () => {
  it('validates inputs and converts GeoJSON once for Leaflet', () => {
    expect(parseCoordinates('34.098, -118.3295')).toEqual(a)
    expect(parseCoordinates('91, 2')).toBeNull()
    expect(parseCoordinates('10, -181')).toBeNull()
    expect(parseCoordinates('LA General')).toBeNull()
    expect(latLng([-118.3295, 34.098])).toEqual([34.098, -118.3295])
  })
  it('snaps a click and a searched place, calculates, visualizes and clears', async () => {
    const fetchMock = mockNetwork()
    const user = userEvent.setup()
    render(<App />)
    await user.click(await screen.findByText('Pick point'))
    await screen.findByText('Snapped 0.0 m')
    await user.type(screen.getByLabelText('Destination'), 'LA General')
    await user.click(await screen.findByText('LA General Hospital'))
    await user.click(screen.getByText('Fastest'))
    await user.click(screen.getByText('Calculate Route'))
    await screen.findByText('1.23 km')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/routes/calculate',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ origin: a, destination: b, mode: 'fastest' }),
      }),
    )
    await user.click(screen.getByText('Algorithm Visualizer'))
    await screen.findByText('Start')
    await user.click(screen.getByRole('button', { name: 'Live Navigation' }))
    await user.click(screen.getByRole('button', { name: 'Clear route' }))
    expect(screen.queryByText('Route summary')).toBeNull()
    expect(screen.getByText('Calculate Route').hasAttribute('disabled')).toBe(true)
  })
  it('reports a rejected coordinate and allows retry', async () => {
    mockNetwork()
    const user = userEvent.setup()
    render(<App />)
    const input = await screen.findByLabelText('Origin')
    await user.type(input, '0, 0{Enter}')
    expect((await screen.findByRole('alert')).textContent).toContain('Too far')
    await user.type(input, '34.098, -118.3295{Enter}')
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
    expect(screen.getByText('Snapped 0.0 m')).toBeTruthy()
  })
})

it('advances, pauses, resets and changes playback speed', () => {
  vi.useFakeTimers()
  const seek = vi.fn()
  const { rerender } = render(<Visualizer trace={playback} frame={0} seek={seek} />)
  fireEvent.change(screen.getByLabelText('Playback speed'), { target: { value: '2' } })
  fireEvent.click(screen.getByText('Start'))
  act(() => {
    vi.advanceTimersByTime(50)
  })
  expect(seek).toHaveBeenCalledWith(1)
  rerender(<Visualizer trace={playback} frame={1} seek={seek} />)
  fireEvent.click(screen.getByText('Pause'))
  expect(screen.getByText('Resume')).toBeTruthy()
  fireEvent.click(screen.getByTitle('Reset animation'))
  expect(seek).toHaveBeenLastCalledWith(0)
})
