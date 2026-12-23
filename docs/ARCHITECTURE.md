# Architecture

Two applications share one versioned HTTP contract. Graph preparation runs as an explicit Python command. Nothing schedules data refreshes.

```mermaid
flowchart TD
    OSM[OpenStreetMap via Overpass] --> XML[OSM XML download]
    XML --> Drive[Drivable way filter]
    Drive --> OX[OSMnx unsimplified MultiDiGraph]
    OX --> Shape[Simplify geometry and enrich costs]
    Shape --> Validate[Validate and read back GraphML]
    Validate --> Disk[(GraphML and metadata)]
    XML --> Cartography[Map features and search index]
    Cartography --> Disk
    Disk --> Service[FastAPI startup]
    Service --> Geo[GeoPandas viewport indexes]
    Service --> Snap[OSMnx nearest nodes]
    Snap --> Search[Keyed Dijkstra]
    Cost[Baseline cost provider] --> Search
    Search --> Result[Ordered edges and GeoJSON]
    Search --> Trace[Optional sampled trace]
    Result --> UI[React and Leaflet]
    Trace --> UI
    Geo --> UI
    Cartography -. cached .-> UI
```

## Preparation

`scripts/prepare_graph.py` reads `app/config.py`. `graph/extract.py` requests roads, features and their referenced nodes in one Overpass XML response. The local filter in `graph/graph_builder.py` applies drive exclusions before OSMnx receives the XML because `graph_from_xml` expects prefiltered ways. This lets the map include context such as paths and parks without making them drivable. OSMnx builds directed arcs, computes original segment lengths, then simplifies the graph and clips it to the configured region. [OSMnx graph and simplification reference](https://osmnx.readthedocs.io/en/stable/user-reference.html).

`graph/graph_loader.py` defines the `GraphStore` protocol and a file implementation. A snapshot contains a graph, metadata, places and map geometry. The store stages each file, reloads the staged graph, validates costs, shape endpoints, counts, version and edge identity, and then replaces individual files with metadata last. A snapshot update is a maintenance operation. Avoid concurrent writers. For transactional publication or multiple replicas, a future store can use a versioned PostGIS schema.

## Request lifecycle

1. FastAPI lifespan loads the cached snapshot and builds GeoPandas spatial indexes. A cache error is logged. Health remains available and dependent endpoints respond with 503.
2. The Vite proxy provides same-origin REST calls. On startup React requests metadata, places and `map.geojson`. A Leaflet GridLayer projects the cached OSM features into browser canvas tiles. An optional raster layer is independent of routing. Search filters local names. Named road results use a representative road endpoint, and polygon features use an interior point.
3. A click, coordinate or search result submits a point to `network/snap`. OSMnx returns an ID and distance. The planner keeps the original point, and the backend repeats snapping on a route request to validate both points against the active graph.
4. `services/navigation.py` supplies the start, target and `Baseline` cost provider to the heap search. Relaxing an outgoing arc records its exact key. The algorithm stops when the target's minimum distance becomes final. The route builder follows predecessors, sums lengths and times, and joins directed shapes without duplicate boundary vertices.
5. The client converts each GeoJSON position to Leaflet order and fits the route. It requests graph features only for the displayed bounds. Labels and arrows use screen-space collision checks. The explorer reports truncation if a viewport exceeds its cap.
6. The visualizer explicitly requests a fresh search with a trace. The normal endpoint skips event recording. The trace records first discovery and settlement, selects evenly spaced settlement indices including both endpoints, and retains frontier positions up to the configured limit. The returned step and position counts are bounded. In-memory collection is linear in discovered nodes. Runtime covers the heap search and predecessor reconstruction, including event bookkeeping when requested. It excludes snapping, serialization and animation.

## Boundaries for later work

- `GraphStore` can be implemented by a database repository. A snapshot version must accompany every external edge reference.
- `Snapper` isolates nearest-node matching. An edge-based implementation will also need a request-local graph view to split arcs at projected positions while preserving direction and length.
- `CostProvider` receives the keyed arc and attributes. It returns a non-negative scalar or `None` to omit the edge. Keep model inference outside the search loop. Freeze weights for the duration of a request. Time-dependent costs would require separate algorithm validation.
- The original road graph stays read-only during requests. New models must be validated on temporally and geographically matched Vellore observations before serving predicted times.
