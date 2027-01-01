"""Puts the web app together.

uvicorn --factory app.web.app:from_settings
"""

from fastapi import FastAPI
from sqlalchemy import Engine

from app import config
from app.storage.database import open_database
from app.storage.file_store import FileStore
from app.web.answers import Errors, answer_errors
from app.web.routes import claims, clients, export, lists, review, upload
from app.web.screens import Screens

CLIENT = "/api/clients/{client_id}"
CLAIM = CLIENT + "/claims/{claim_id}"


def make_app(engine: Engine, store: FileStore) -> FastAPI:
    app = FastAPI(
        title="GST refund tool",
        responses={code: {"model": Errors} for code in (400, 404, 409, 422, 500)},
    )
    app.state.engine, app.state.store = engine, store
    answer_errors(app)
    app.include_router(clients.router, prefix="/api/clients", tags=["Clients"])
    app.include_router(lists.router, prefix=CLIENT, tags=["Client box"])
    app.include_router(claims.router, prefix=CLIENT + "/claims", tags=["Claims"])
    app.include_router(upload.router, prefix=CLAIM, tags=["Upload"])
    app.include_router(review.inward, prefix=CLAIM + "/inward", tags=["Review, inward"])
    app.include_router(review.outward, prefix=CLAIM + "/outward", tags=["Review, outward"])
    app.include_router(export.router, prefix=CLAIM + "/export", tags=["Export"])
    app.mount("/", Screens(directory=config.SCREENS_FOLDER, html=True))  # last: it takes the rest
    return app


def from_settings() -> FastAPI:
    return make_app(open_database(config.database_url()), FileStore(config.files_folder()))
