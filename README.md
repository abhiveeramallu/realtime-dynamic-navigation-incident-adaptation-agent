# ResQRoute

Phase 1 is a desktop research application for inspecting and routing over real Vellore roads. The backend calculates routes locally. The initial example runs from Shivam Hospital to Vellore Fort. Select **Clear** to plan another trip.

**Research use only.** Estimated times use static speeds. This baseline omits live traffic, incidents, emergency exemptions, turn restrictions and time-dependent rules. Do not use it for dispatch.

## Run the included snapshot

Use Python 3.11 and Node 22 with npm. Start both terminals in this directory. Installation needs package registry access. The cached graph, local map, font and place search work offline after installation.

**Terminal 1 — FastAPI**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — React**

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [ResQRoute](http://127.0.0.1:5173/), [interactive API docs](http://127.0.0.1:8000/docs) or [health](http://127.0.0.1:8000/api/v1/health). Vite proxies `/api` to port 8000. Use Ctrl+C in each terminal to stop.

The supplied snapshot has **7,055 nodes** and **18,434 directed edges**. The opening shortest route spans 52 edges and 53 nodes, totals 5,214.626 m rounded to the millimeter, and displays as 5.21 km. The 17.1 m and 40.5 m offsets are separate. Search timing varies across requests.

## Try the interface

1. **Live Navigation** lets you clear the example and click the map twice. Alternatively use the crosshair beside a field, select a local search result, or type a coordinate such as `12.9541556, 79.1412212` and press Enter. Expand **Snapped** or click a pin to compare coordinates. The pins mark junctions.
2. Select **Shortest** or **Fastest**, then **Calculate Route**. Select a road segment to focus its shape and inspect the direction, OSM way, speed source and edge key. Select the row again to return to the route.
3. **Road Network Explorer** shows viewport-filtered edges and junctions at zoom 14+. Enable direction arrows and distances at zoom 16+. Closely spaced annotations are suppressed. Click a junction or road for its attributes. Use the layers menu on the navigation screen for the same overlays.
4. **Algorithm Visualizer** loads a separate trace. Start, pause, resume, reset, seek or change speed. Gray marks unvisited nodes, yellow the frontier, cyan settled nodes and green the final route. A sampled trace still shows complete counts.
5. **Overview** shows the source and graph version. **System Architecture** explains how a route is calculated.

## Rebuild or change region

Copy `backend/.env.example` to `backend/.env` if needed. Set `RESQ_REGION` and `RESQ_BBOX` together. The bounding box uses [west, south, east, north] in degrees. The name labels the snapshot and the bounding box determines extraction. To keep the bundled Vellore graph during experiments, set `RESQ_GRAPH_DIR` to a separate absolute directory.

From `backend/`, run one of these commands, then restart FastAPI and refresh the browser.

```sh
# Explicitly download the configured small region and replace its snapshot.
../.venv/bin/python -m scripts.prepare_graph

# Reprocess a previously downloaded XML file without calling Overpass.
../.venv/bin/python -m scripts.prepare_graph --from-xml ../data/raw/network.osm
```

The script prints metadata after validating and reloading staged GraphML. The raw file appears after downloading and is ignored by Git. The included snapshot requires no raw file. When reusing XML, ensure it covers the configured bounding box and contains full way nodes. Its modification time supplies the download date. The Overpass source timestamp is recorded separately.

The default extraction uses one public Overpass query. Availability and capacity vary. If it times out, retain the working cache, retry later, shrink the region, or configure `RESQ_OVERPASS_URL` for another compatible service. A degraded health response indicates a missing or invalid cache. Inspect the server log and prepare the graph before restarting. Startup never downloads data.

## Run the checks

From the workspace root, with dependencies installed, run

```sh
.venv/bin/python -m pytest -q
cd frontend
npm test
npm run build
```

The backend suite covers an isolated graph fixture, a real NH38 way, GraphML round trips, API failures and the full cached Vellore graph. The Vellore integration test compares both example pairs in both modes against NetworkX and independently sums the shape-point distances for every edge. It expects the bundled data in `data/graph`. For only the isolated tests, add `--ignore=backend/tests/test_vellore.py` to the root pytest command. The frontend uses Vitest, jsdom and Testing Library. It mocks HTTP and the Leaflet canvas. Use the walkthrough above for a browser check with the real backend.

## Map data and licensing

The bundled graph, place data, map GeoJSON and OSM test extract derive from [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and are distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). ResQRoute filters roads, simplifies topology and adds estimated costs. The extraction code and derived database are included. Preserve attribution and applicable database license terms when redistributing.

The default Leaflet grid renders the local OSM extract. **Online street map** requests only current browser map tiles from [standard OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/). Preserve the visible attribution and browser referrer, respect normal HTTP caching and avoid bulk downloads or offline tile prefetching. For another provider, copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_TILE_URL` and `VITE_TILE_ATTRIBUTION` to a licensed XYZ template and the provider's required credit. Vite values are public. Restart Vite after editing. The overlay graph always uses the local snapshot.

## Documentation

- [Architecture and data flow](docs/ARCHITECTURE.md)
- [Graph model, measurements and fallback speeds](docs/GRAPH_MODEL.md)
- [REST API and examples](docs/API_REFERENCE.md)
- [Milestones, verification and future work](docs/IMPLEMENTATION_ROADMAP.md)
# realtime-dynamic-navigation-incident-adaptation-agent
