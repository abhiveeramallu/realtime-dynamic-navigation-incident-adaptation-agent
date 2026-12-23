import json
import logging
from contextlib import asynccontextmanager
from xml.etree.ElementTree import ParseError

import networkx as nx
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from app.api.routes import router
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
        try:
            snapshot = repository.load()
            app.state.navigation = Navigation(snapshot, config.max_snap_m)
            app.state.basemap = json.dumps(snapshot.basemap, separators=(",", ":")).encode()
        except (OSError, ValueError, ParseError, nx.NetworkXException, KeyError):
            logging.exception(
                "Could not load the road snapshot. Run python -m scripts.prepare_graph"
            )
        yield

    app = FastAPI(title="ResQRoute", version="1.0", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.include_router(router)
    return app


app = create_app()
