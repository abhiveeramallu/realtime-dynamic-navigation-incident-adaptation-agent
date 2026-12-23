export type Point = { lat: number; lon: number }
export type XY = [number, number]
export type Place = Point & { name: string; kind: string }
export type Snap = { original: Point; snapped: Point; node_id: number; distance_meters: number }
export type Selection = { point: Point; name: string; snap?: Snap }
export type Side = 'origin' | 'destination'
export type Mode = 'distance' | 'fastest'
export type Page =
  | 'Overview'
  | 'Live Navigation'
  | 'Road Network Explorer'
  | 'Traffic Sensor Explorer'
  | 'Algorithm Visualizer'
  | 'System Architecture'
export type Metadata = {
  region: string
  bbox: [number, number, number, number]
  graph_version: string
  source: string
  download_date: string
  node_count: number
  edge_count: number
  max_snap_m: number
}
export type Junction = Point & {
  node_id: number
  street_count: number
  incoming: number
  outgoing: number
}
export type Edge = {
  monitored?: boolean | null
  source: number
  destination: number
  key: number
  osmid: number | number[] | null
  name: string | null
  highway: string
  oneway: boolean
  length_meters: number
  baseline_speed_kmph: number
  speed_source: 'fallback' | 'maxspeed'
  baseline_travel_time_seconds: number
  geometry: { type: 'LineString'; coordinates: XY[] }
  access: Record<string, string>
}
export type Route = {
  origin: Snap
  destination: Snap
  mode: Mode
  route_id: string
  graph_version: string
  distance_meters: number
  estimated_travel_time_seconds: number
  edges: Edge[]
  node_ids: number[]
  stats: { visited_nodes: number; edge_relaxations: number; execution_ms: number; route_nodes: number }
  geometry: Edge['geometry']
}
export type Trace = {
  sampled: boolean
  route: Route
  positions: Record<number, XY>
  steps: { settled: number; discovered: number[]; visited_nodes: number; edge_relaxations: number }[]
}
export type Layers = {
  sensors: boolean
  connections: boolean
  monitored: boolean
  roads: boolean
  junctions: boolean
  arrows: boolean
  labels: boolean
  route: boolean
  tiles: boolean
}
export type MapData = {
  features: {
    geometry: { type: 'Polygon'; coordinates: XY[][] } | { type: 'LineString'; coordinates: XY[] }
    properties: { kind: string; name: string | null; ref: string | null }
  }[]
}
export type Results<T> = { items: T[]; total: number }

export type MappingStatus = 'matched' | 'ambiguous' | 'unresolved'
export type Sensor = {
  sensor_id: string
  latitude: number
  longitude: number
  status: MappingStatus
  confidence: number
  direction_status: 'unverified'
  road_lon: number | null
  road_lat: number | null
  distance_m: number | null
  source: number | null
  destination: number | null
  key: number | null
  name: string
  highway: string
  ref: string
  osmid: string
  geometry: Edge['geometry'] | null
  candidates: number
  margin: number | null
  neighbor_support: number | null
  graph_version: string
}
export type Coverage = {
  graph_version: string
  sensors: number
  matched: number
  ambiguous: number
  unresolved: number
  monitored_edges: number
  total_edges: number
  unmonitored_edges: number
  edge_percent: number
  length_percent: number
}
export type TrafficNetwork = { sensors: Sensor[]; coverage: Coverage }

export type Observation = {
  local_time: string
  timestamp: string | null
  mph: number | null
  kmh: number | null
  missing: boolean
  clock_gap: boolean
}
export type DayProfile = {
  sensor_id: string
  day: string
  timezone: string
  missing: number
  samples: Observation[]
  weekly: { weekday: string; observed: number; mean_mph: number | null }[]
}
