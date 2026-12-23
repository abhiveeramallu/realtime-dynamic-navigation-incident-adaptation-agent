# Road graph and cost model

## Snapshot

The supplied graph covers a rectangular portion of Vellore in Tamil Nadu, India. Its bounds are 79.098°E to 79.176°E and 12.885°N to 12.986°N. See [metadata](../data/graph/metadata.json) for the version and timestamps. The graph uses WGS 84 geographic coordinates.

| Bundled snapshot | Count |
| --- | ---: |
| Routing nodes | 7,055 |
| Directed edges | 18,434 |
| One-way edges | 472 |
| Shapes with intermediate coordinates | 8,170 |
| Weakly connected components | 14 |
| Edges with a parsed speed limit | 48 |
| Edges using a fallback | 18,386 |

## Topology

The graph is a NetworkX `MultiDiGraph`. The integer node key is an OSM node ID. `x` is longitude, `y` latitude. The API reports `lon` and `lat`. `street_count` counts physical incident streets using OSMnx. Incoming and outgoing degrees count directed edge instances, including parallel roads. A node can be an intersection, endpoint or point where relevant road attributes change.

The drive filter excludes non-vehicular ways, service roads, tracks, private or explicitly denied vehicle access, area features and reversible or alternating one-way rules. OSMnx respects ordinary one-way streets, reversed one-way tags and roundabouts. Bidirectional ways normally produce two arcs. The filter is conservative and does not infer emergency privileges. Conditional metadata is retained where available. Turn relations, gates, time windows and individual vehicle exceptions are outside this baseline.

The graph retains disconnected components, dead ends and parallel arcs. Simplification preserves topology and changes in road class, maxspeed, one-way or access attributes. Geometry-only vertices become ordered coordinates in an edge. Boundary clipping can remove a route that would leave the region and reenter it. A nearest node can be on the other side of a barrier, on a divided road or in a disconnected component.

## Edge identity and attributes

The identifier is `(graph_version, source, destination, key)`. Never join snapshots by edge key alone. A simplified arc can carry multiple OSM way IDs, names or tag values. The API exposes `osmid`, nullable `name`, `highway`, `oneway`, `access`, speed provenance, costs and GeoJSON `geometry` on each ordered edge. Original OSM tags, including `maxspeed` where provided, remain in GraphML. Unknown names remain null. The UI labels them by class.

| Field | Baseline meaning |
| --- | --- |
| `length_meters` | OSMnx `length` summed along the road |
| `baseline_speed_kmph` | Numeric posted speed or class assumption |
| `speed_source` | `maxspeed` or `fallback` |
| `baseline_travel_time_seconds` | `length_meters × 3.6 / baseline_speed_kmph` |
| `historical_predicted_travel_time_seconds` | null |
| `incident_delay_seconds` | null |
| `dynamic_travel_time_seconds` | null |
| `is_blocked` | null |

GraphML has no null scalar. Missing future fields are restored to Python `None` on load and JSON `null` on output. Nothing infers incidents or historical speeds.

## Measurement and geometry

OSMnx assigns great-circle lengths in meters **before simplification** to consecutive OSM shape points. Simplification adds those lengths and preserves a LineString. An original segment without intermediate points uses its two original vertices. The graph validator checks that the coordinates begin and end at their directed nodes. The real integration test recomputes every shape's length as a sum across consecutive positions. No calculation treats angular degrees as meters.

For ordered selected edges `E`, road distance is `sum(e.length_meters for e in E)`. Time is the sum of the same edges' baseline times. Off-network snapping offsets are separate and never enter either sum. API totals retain floating-point precision. The UI rounds the completed sum for readability and shows meters in the distance tooltip. Each edge retains its full geometry. GeoJSON positions are `[longitude, latitude]`, Leaflet positions are `[latitude, longitude]`.

## Speed assumptions

Explicit positive numeric limits accept km/h, kph, kmh or mph. Miles per hour are multiplied by 1.609344. The lowest parseable value is used for multiple values. Missing and unparseable limits use the following configurable code table in `backend/app/graph/graph_builder.py`.

| Class | km/h |
| --- | ---: |
| motorway | 80 |
| trunk | 60 |
| primary | 50 |
| secondary | 40 |
| tertiary | 35 |
| unclassified and link roads | 30 |
| residential and unknown | 25 |
| living_street and service | 15 |

These are modeling assumptions. The standard filter excludes service roads. The table does not supply observed speeds, legal advice or emergency travel guarantees.

## Routing and validation

Shortest minimizes meters. Fastest minimizes baseline seconds. The custom binary heap permits stale entries and discards them on pop. A successful relaxation improves a tentative cost. Every key is examined independently. The predecessor list stores keyed edges, so a tie can select any optimal edge without ambiguity. Complexity is O((V + E) log(E + 1)) with O(V + E) auxiliary space in the worst case. Tests compare optimal cost to `networkx.single_source_dijkstra` using the corresponding weight attribute.

Identical snapped endpoints yield a single node, zero edges, zero cost and a two-position GeoJSON LineString with the same point repeated. Invalid coordinates, distant selections and disconnected routes have explicit API errors.
