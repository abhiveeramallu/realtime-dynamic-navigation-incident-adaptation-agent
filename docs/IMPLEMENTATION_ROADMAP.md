# Milestones and verification

Commands assume the installations in the [README](../README.md). Run them from the stated directory.

## 1. Prepare and persist the network

- Files include `backend/app/config.py`, `backend/.env.example`, `backend/app/graph/`, `backend/scripts/prepare_graph.py` and `data/graph/`.
- OSMnx builds and simplifies an actual directed network. Validation checks typed costs, node positions, geometry endpoints and a GraphML round trip. The map and place search use separate cached data.
- From `backend/` run `../.venv/bin/python -m scripts.prepare_graph` for a refresh or use `--from-xml ../data/raw/network.osm` to reuse a local download. Run `../.venv/bin/python -m pytest tests/test_graph.py -q` to test preparation and storage offline.
- Expect a version, source, timestamp, bounds and counts. The bundled graph has 7,055 nodes and 18,434 directed edges. A new extraction may differ.
- Public Overpass availability and OSM completeness constrain coverage. Each snapshot is bounded. Versions change on rebuild.

## 2. Route and expose REST APIs

- Files include `backend/app/main.py`, `api/`, `schemas/`, `routing/`, `services/`, `backend/requirements.txt` and `backend/tests/`.
- The backend snaps selections, selects costs, runs keyed Dijkstra, joins road geometries and optionally collects a sampled trace. NetworkX serves as an independent optimal-cost check.
- From `backend/` run `../.venv/bin/python -m uvicorn app.main:app`. In a second terminal run `../.venv/bin/python -m pytest -q` from the same directory. Use the [API examples](API_REFERENCE.md).
- Expect healthy graph status, ordered edge triples and a GeoJSON LineString. Invalid selections and unreachable paths return HTTP 422 and 409 respectively.
- Nearest-node snapping can be imprecise. The maximum accepted distance defaults to 400 m. Static speed limits and class assumptions are the only timing inputs.

## 3. Build navigation, inspection and playback

- Files include `frontend/package.json`, `frontend/vite.config.ts` and `frontend/src/` with React components, maps, pages, API client, types and styles.
- From `frontend/` run `npm run dev`, `npm test` and `npm run build`. Expect an interactive application, four passing component and integration tests, and a production bundle in `frontend/dist`.
- In a desktop browser try the default trip, click two new points, change cost modes, open road details and play the animation. Verify the route follows bends and the map shows the local credit.
- The local layer contains a subset of cartographic features. It is limited to the extracted area. Graph items are capped per viewport and labels are collision-filtered. The browser displays sampling when applicable.

## 4. Verify the integrated baseline

- Files include `pytest.ini`, `backend/pyproject.toml`, `backend/tests/test_vellore.py`, `frontend/src/App.test.tsx`, `README.md` and `docs/`.
- From the root run `.venv/bin/python -m pytest -q`. Expect 20 tests to pass with the supplied snapshot. The suite makes no external requests. From `frontend/` run `npm test` and `npm run build`.
- The real-graph test checks all edge lengths and compares shortest and fastest costs on two Vellore trips. Browser tests cover map clicks, snapped selections, searching, segment inspection and playback. Browser checks are manual. The automated frontend suite isolates Leaflet using a test double.
- Counts apply to the released snapshot. If experimenting with another region, retain the bundled Vellore snapshot for regression tests.

## Future phases

No historical prediction, synthetic incidents, attention model or explanation generator runs in Phase 1.

1. Improve geographical accuracy with nearest-edge snapping, temporary split edges, turn restrictions and better access handling. Validate against locally surveyed journeys.
2. Establish data provenance and align local observations using direction, coordinates, sensor IDs, timestamps and snapshot versions. Evaluate baseline error before comparing regression or graph models. Data from another city needs separate validation.
3. Evaluate independently versioned historical and incident models. Freeze accepted costs per search. Model outputs should carry provenance, uncertainty and fallback behavior.
4. Add cost comparisons, explanations and counterfactual tests only once validated predictions and incident effects exist. Consider PostGIS behind the existing storage interface as coverage and query volume grow.
