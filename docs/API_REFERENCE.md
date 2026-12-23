# ResQRoute REST API

The base URL is `http://127.0.0.1:8000/api/v1`. The running server serves [OpenAPI](http://127.0.0.1:8000/openapi.json) and [Swagger UI](http://127.0.0.1:8000/docs). Use JSON request bodies and decimal degrees. Pydantic schemas live in `backend/app/schemas/models.py`.

| Method and path | Inputs | Result |
| --- | --- | --- |
| `GET /health` | None | `status`, `graph_available`, `graph_version` |
| `GET /network/metadata` | None | Region, bounding box, source, download date, OSM timestamp, version, edge/node counts, maximum snap distance |
| `GET /network/places` | Optional `q` substring | Local place names, kinds, latitudes and longitudes |
| `GET /network/map.geojson` | Optional `If-None-Match` | Map context FeatureCollection or HTTP 304 |
| `GET /network/nodes` | `bbox`, optional `limit` | Nodes in the viewport |
| `GET /network/edges` | `bbox`, optional `limit` | Full directed edges intersecting the viewport |
| `GET /network/nodes/{node_id}` | Integer OSM ID | Coordinates, street count, incoming and outgoing degrees |
| `GET /network/edges/{source}/{destination}/{key}` | Three integers | A particular directed road, its shape, speed, access and costs |
| `POST /network/snap` | `Point` | Original and snapped points, `node_id` and `distance_meters` |
| `POST /routes/calculate` | `RouteRequest` | Optimal keyed route with complete geometry, metrics and timing |
| `POST /routes/trace` | `RouteRequest` | Route, bounded steps and node positions, `sampled` flag |

## Examples

```sh
base=http://127.0.0.1:8000/api/v1
curl "$base/health"
curl "$base/network/metadata"
curl "$base/network/places?q=Vellore"
curl "$base/network/nodes?bbox=79.13,12.92,79.14,12.93&limit=5"
curl "$base/network/edges?bbox=79.13,12.92,79.14,12.93&limit=3"
curl "$base/network/nodes/767038821"
curl "$base/network/edges/767038821/9947422775/0"
curl -H 'Content-Type: application/json' -d '{"lat":12.9541556,"lon":79.1412212}' "$base/network/snap"
```

Viewport bounds are `west,south,east,north`. Results are `{"items":[...],"total":N}`. The total counts matches before truncation. Default limits are 2,000 nodes and 2,500 edges. A limit must be 1–5,000. Narrow the bounds to see omitted items. A crossing road is returned even if both endpoints fall outside the box.

The following example routes from Shivam Hospital to Vellore Fort on the supplied snapshot.

```sh
trip='{"origin":{"lat":12.9522294,"lon":79.144835},"destination":{"lat":12.9204669,"lon":79.1281816346708},"mode":"distance"}'
curl -H 'Content-Type: application/json' -d "$trip" "$base/routes/calculate"
curl -H 'Content-Type: application/json' -d "$trip" "$base/routes/trace"
```

`Point` has `lat` in [-90,90] and `lon` in [-180,180]. `RouteRequest` has two points and optional `mode`, either `distance` (default) or `fastest`. Extra fields are rejected.

## Reading a route

- `route_id` identifies this computation. `graph_version` identifies the loaded snapshot. A trace is a fresh calculation and has its own ID.
- `algorithm` is `dijkstra`. `mode` identifies the minimized cost.
- `origin` and `destination` are snap results. Their point objects use named fields. Geometry and trace positions use GeoJSON order.
- `node_ids` and `edges` are ordered. Each entry of `edges` includes `source`, `destination`, `key` and the [edge attributes](GRAPH_MODEL.md). `geometry` is the combined GeoJSON LineString.
- `distance_meters` and `estimated_travel_time_seconds` exclude snapping gaps.
- `stats` contains `visited_nodes`, `edge_relaxations`, `route_nodes` and `execution_ms`. The first two count settled nodes and successful improvements.

A trace contains `route`, `steps`, `positions` and `sampled`. Positions map stringified node IDs to [longitude, latitude]. Each step adds `discovered` IDs to the frontier and moves `settled` to the settled set. The counters in each step are cumulative. The default limit is 1,500 displayed nodes and at most 1,500 steps. Sampling preserves the first and last settled nodes. The full optimal route is always returned.

## Errors

| HTTP status | Meaning |
| --- | --- |
| 404 | Unknown OSM node or directed edge |
| 409 | No directed route exists between the snapped nodes |
| 422 | Invalid request, geographical bounds, mode or snap distance |
| 503 | No usable snapshot at startup |

Domain errors have a `detail` string. Pydantic validation errors have a `detail` array of field violations. Health returns 200 and `degraded` if the process is running without a usable graph.
