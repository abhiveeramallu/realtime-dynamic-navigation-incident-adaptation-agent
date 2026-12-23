import type { Mode, Point, Route, Snap, Trace, XY } from '../types'

export async function api<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch('/api/v1' + path, {
    signal,
    ...(body !== undefined && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  })
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail
    throw new Error(
      typeof detail === 'string'
        ? detail
        : response.status === 422
          ? 'Check the latitude and longitude.'
          : 'Network unavailable. Check the local API and graph cache.',
    )
  }
  return response.json()
}

export const snap = (p: Point) => api<Snap>('/network/snap', p)
export const calculate = (origin: Point, destination: Point, mode: Mode) =>
  api<Route>('/routes/calculate', { origin, destination, mode })
export const trace = (route: Route, signal: AbortSignal) =>
  api<Trace>(
    '/routes/trace',
    { origin: route.origin.original, destination: route.destination.original, mode: route.mode },
    signal,
  )
export const latLng = ([lon, lat]: XY): XY => [lat, lon]
export const coordinates = (p: Point) => p.lat.toFixed(6) + ', ' + p.lon.toFixed(6)
export const distance = (m: number) => (m >= 1000 ? (m / 1000).toFixed(2) + ' km' : m.toFixed(1) + ' m')
export const duration = (s: number) =>
  Math.round(s) < 60
    ? Math.round(s) + ' s'
    : Math.floor(Math.round(s) / 60) + 'm ' + (Math.round(s) % 60) + 's'
export const roadName = (e: { name: string | null; highway: string }) =>
  e.name || e.highway[0].toUpperCase() + e.highway.slice(1).replaceAll('_', ' ') + ' road'
