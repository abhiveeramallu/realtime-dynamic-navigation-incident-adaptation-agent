import L from 'leaflet'
import type { MapData, Place, XY } from '../types'

type Ink = [number, string, number]
type Path = { path: Path2D; ink: Ink; bounds: L.Bounds }
type Label = { point: L.Point; text: string; rank: number; type: string; angle: number }

const land: Record<string, string> = {
  water: '#13426b',
  scrub: '#173633',
  forest: '#163831',
  park: '#1c4039',
  wood: '#1b3933',
  recreation_ground: '#183936',
  grass: '#193930',
  farmland: '#1b3030',
  orchard: '#203e35',
  hospital: '#362b40',
  college: '#252f44',
  university: '#252e44',
  fort: '#243739',
  commercial: '#252d41',
  industrial: '#272e3d',
  residential: '#1c2738',
}
function style(kind: string, polygon: boolean, z: number): Ink {
  const scale = Math.max(0.7, Math.min(3.8, 1.19 ** (z - 14)))
  if (polygon) return [kind === 'water' ? 1 : 0, land[kind] || '#202c3e', 0]
  if (kind === 'river') return [1, land.water, 2]
  if (kind === 'rail') return [3, '#506078', 1.7 * scale]
  if (/^(trunk|motorway)/.test(kind)) return [8, '#687e96', 5 * scale]
  if (/^primary/.test(kind)) return [7, '#61768f', 4.6 * scale]
  if (/^(secondary|tertiary)/.test(kind)) return [6, '#516782', 3.6 * scale]
  if (kind === 'unclassified') return [5, '#425774', 2.7 * scale]
  if (kind === 'residential') return [4, '#394d65', 1.95 * scale]
  return [2, '#2b3d52', 1.25 * scale]
}

function project([lon, lat]: XY, z: number) {
  return L.CRS.EPSG3857.latLngToPoint(L.latLng(lat, lon), z)
}

// Project once per zoom. Tile boundaries share one set of collision-tested labels.
function prepare(data: MapData, places: Place[], z: number) {
  const paths: Path[] = [],
    candidates: Label[] = []
  for (const { geometry: g, properties: p } of data.features) {
    const polygon = g.type === 'Polygon'
    const points = (g.type === 'Polygon' ? g.coordinates[0] : g.coordinates).map((xy) => project(xy, z))
    const ink = style(p.kind, polygon, z)
    const path = new Path2D()
    const bounds = L.bounds(points)
    path.moveTo(points[0].x, points[0].y)
    for (let i = 1; i < points.length; i++) path.lineTo(points[i].x, points[i].y)
    if (polygon) path.closePath()
    paths.push({ path, ink, bounds })
    if (p.kind === 'water' && p.name && bounds.getSize().x > 62) {
      candidates.push({ point: bounds.getCenter(), type: 'water', rank: 4, text: p.name, angle: 0 })
    }
    if (polygon || (ink[0] < 4 && p.kind !== 'river')) continue
    let since = 0
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1],
        b = points[i]
      since += b.distanceTo(a)
      let angle = Math.atan2(b.y - a.y, b.x - a.x)
      if (angle > Math.PI / 2 || angle < -Math.PI / 2) angle += Math.PI
      const point = a.add(b).divideBy(2)
      if (p.kind === 'river' && p.name && since > 220) {
        candidates.push({ point, text: p.name, type: 'water', rank: 3, angle })
        since = 0
      } else if (p.ref && /^(I|US|CA) ?\d/.test(p.ref) && since > 43) {
        candidates.push({ point, text: p.ref.split(';')[0], type: 'shield', rank: 4, angle: 0 })
        since = 0
      } else if (
        p.kind !== 'river' &&
        p.name &&
        since > Math.max(105, p.name.length * 7) &&
        (ink[0] >= 6 || z >= 15)
      ) {
        candidates.push({ point, text: p.name, type: 'road', rank: 7, angle })
        since = 0
      }
    }
  }
  for (const p of places) {
    const rank = (
      {
        city: 0,
        fort: 1,
        suburb: 2,
        quarter: 3,
        neighbourhood: 3,
        village: 3,
        station: 4,
        university: 4,
        bus_station: 5,
        hospital: 6,
        college: 7,
      } as Record<string, number>
    )[p.kind]
    if (rank === undefined || (rank >= 4 && z < 14)) continue
    candidates.push({ point: project([p.lon, p.lat], z), text: p.name, type: p.kind, rank, angle: 0 })
  }
  const labels: Label[] = []
  const occupied: L.Bounds[] = []
  for (const l of candidates.sort((a, b) => a.rank - b.rank)) {
    const text = l.type === 'hospital' && z < 16 ? '' : l.text
    const gap = l.type === 'hospital' && z < 16 ? 36 : l.type === 'shield' ? 20 : 11
    const radius = L.point(text.length * 3.6 + gap, gap + Math.abs(Math.sin(l.angle)) * text.length * 3)
    const bounds = L.bounds(l.point.subtract(radius), l.point.add(radius))
    if (occupied.some((o) => o.intersects(bounds))) continue
    if (labels.some((other) => l.text === other.text && l.point.distanceTo(other.point) < 360)) continue
    labels.push(l)
    occupied.push(bounds)
  }
  return { paths: paths.sort((a, b) => a.ink[0] - b.ink[0]), labels }
}

function drawLabel(c: CanvasRenderingContext2D, l: Label, z: number) {
  c.save()
  c.translate(l.point.x, l.point.y)
  c.rotate(l.angle)
  c.textAlign = 'center'
  c.textBaseline = 'middle'
  const city = l.type === 'city',
    district = ['quarter', 'suburb', 'neighbourhood', 'village'].includes(l.type)
  const small = l.type === 'road' || l.type === 'water'
  c.font =
    (city ? '650 20px' : district ? '630 12px' : small ? '500 11.5px' : '550 12px') +
    ' "Inter Variable", sans-serif'
  c.letterSpacing = city ? '3px' : district ? '1.3px' : l.type === 'water' ? '1.2px' : '0px'
  if (l.type === 'shield') {
    c.beginPath()
    c.roundRect(-17, -8, 34, 16, 4)
    c.fillStyle = l.text.startsWith('I ') ? '#755627' : '#385679'
    c.fill()
    c.lineWidth = 1
    c.strokeStyle = l.text.startsWith('I ') ? '#bd975e' : '#6482a5'
    c.stroke()
    c.fillStyle = '#fff1ce'
    c.font = 'bold 9px "Inter Variable",sans-serif'
    c.fillText(l.text, 0, 0)
  } else {
    if (l.type === 'hospital') {
      c.beginPath()
      c.roundRect(-7, -7, 14, 14, 4)
      c.fillStyle = '#944456'
      c.fill()
      c.fillStyle = '#ffced2'
      c.fillRect(-4, -1, 8, 2)
      c.fillRect(-1, -4, 2, 8)
      c.translate(0, 17)
    }
    if (l.type !== 'hospital' || z >= 16) {
      const text = city || district ? l.text.toUpperCase() : l.text
      c.lineWidth = 3.2
      c.strokeStyle = l.type === 'water' ? '#13426b' : '#142133'
      c.strokeText(text, 0, 0)
      c.fillStyle = city
        ? '#c8d6e9'
        : district
          ? '#95a8c1'
          : l.type === 'water'
            ? '#87c6f7'
            : l.type === 'road'
              ? '#acbdd1'
              : l.type === 'fort'
                ? '#accabd'
                : '#a2b1c6'
      c.fillText(text, 0, 0)
    }
  }
  c.restore()
}

export function localTiles(data: MapData, places: Place[]) {
  let cached: ReturnType<typeof prepare> | undefined
  let zoom: number
  class LocalGrid extends L.GridLayer {
    createTile({ x, y, z }: L.Coords) {
      if (z !== zoom || !cached) {
        cached = prepare(data, places, z)
        zoom = z
      }
      const canvas = document.createElement('canvas')
      const pixelRatio = Math.min(2, window.devicePixelRatio || 1)
      canvas.width = canvas.height = 512 * pixelRatio
      const c = canvas.getContext('2d')!
      c.scale(pixelRatio, pixelRatio)
      c.fillStyle = '#172333'
      c.fillRect(0, 0, 512, 512)
      c.translate(-x * 512, -y * 512)
      const tile = L.bounds([x * 512 - 30, y * 512 - 30], [x * 512 + 542, y * 512 + 542])
      c.lineCap = c.lineJoin = 'round'
      const visible = cached.paths.filter((p) => p.bounds.intersects(tile))
      for (const {
        ink: [rank, color, width],
        path,
      } of visible) {
        if (!width) {
          c.fillStyle = color
          c.fill(path)
        } else {
          if (rank === 3) c.setLineDash([6, 5])
          if (rank >= 6) {
            c.strokeStyle = '#142030'
            c.lineWidth = width + 2.5
            c.stroke(path)
          }
          c.strokeStyle = color
          c.lineWidth = width
          c.stroke(path)
          if (rank === 3) c.setLineDash([])
        }
      }
      for (const label of cached.labels) {
        if (
          Math.abs(label.point.x - x * 512 - 256) <= 416 &&
          Math.abs(label.point.y - y * 512 - 256) <= 416
        )
          drawLabel(c, label, z)
      }
      return canvas
    }
  }
  return new LocalGrid({ tileSize: 512, updateWhenIdle: true, keepBuffer: 1 })
}
