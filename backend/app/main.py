from app.graph.map_layer import LocalMap
import logging
from contextlib import asynccontextmanager
from xml.etree.ElementTree import ParseError

import networkx as nx
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from app.api.routes import router
from app.api.traffic import router as traffic_router
from app.traffic.store import Traffic
from app.config import REGION
from app.config import Settings
from app.graph.graph_loader import GraphMLStore, GraphStore
from app.services.navigation import Navigation


def create_app(settings: Settings | None = None, store: GraphStore | None = None) -> FastAPI:
    config = settings or Settings()
    repository = store or GraphMLStore(config.graph_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = config
        app.state.navigation = None
        app.state.traffic = None
        try:
            snapshot = repository.load()
            app.state.navigation = Navigation(snapshot, config.max_snap_m)
            app.state.basemap = LocalMap(app.state.navigation)
        except (OSError, ValueError, ParseError, nx.NetworkXException, KeyError):
            logging.exception(
                "Could not load the road snapshot. Run python -m scripts.prepare_graph"
            )
        if app.state.navigation and app.state.navigation.metadata.region==REGION:
            try:
                app.state.traffic=Traffic(app.state.navigation)
                app.state.navigation.monitored=app.state.traffic.monitored
            except (ValueError, KeyError, OSError):
                logging.exception('Failed to connect METR-LA to the active road snapshot')
        yield

    app = FastAPI(title="ResQRoute", version="1.0", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.include_router(router)
    app.include_router(traffic_router)
    return app


app = create_app()
