"""Puts the web app together.

uvicorn --factory app.web.app:from_settings
"""

from fastapi import APIRouter, Depends, FastAPI
from sqlalchemy import Engine

from app import config
from app.setup.accounts import add_from_settings
from app.storage.database import open_database
from app.storage.file_store import FileStore
from app.web.answers import Errors, answer_errors
from app.web.needs import who_is_it
from app.web.routes import claims, clients, export, lists, review, sign_in, upload
from app.web.screens import Screens

CLIENT = "/api/clients/{client_id}"
CLAIM = CLIENT + "/claims/{claim_id}"


def make_app(engine: Engine, store: FileStore, adds_accounts: bool = False) -> FastAPI:
    """`adds_accounts` lets whoever opens it create an account. Only for one's own computer, as
    online that could be a stranger.
    """
    app = FastAPI(
        title="GST refund tool",
        responses={code: {"model": Errors} for code in (400, 401, 404, 409, 422, 500)},
    )
    app.state.engine, app.state.store = engine, store
    app.state.adds_accounts = adds_accounts
    answer_errors(app)
    app.include_router(sign_in.open_to_all, prefix="/api/sign-in", tags=["Sign-in"])
    app.include_router(_behind_sign_in(), dependencies=[Depends(who_is_it)])
    app.mount("/", Screens(directory=config.SCREENS_FOLDER, html=True))  # last: it takes the rest
    return app


def _behind_sign_in() -> APIRouter:
    all_ = APIRouter()
    all_.include_router(sign_in.router, prefix="/api/sign-in", tags=["Sign-in"])
    all_.include_router(clients.router, prefix="/api/clients", tags=["Clients"])
    all_.include_router(lists.router, prefix=CLIENT, tags=["Client box"])
    all_.include_router(claims.router, prefix=CLIENT + "/claims", tags=["Claims"])
    all_.include_router(upload.router, prefix=CLAIM, tags=["Upload"])
    all_.include_router(review.inward, prefix=CLAIM + "/inward", tags=["Review, inward"])
    all_.include_router(review.outward, prefix=CLAIM + "/outward", tags=["Review, outward"])
    all_.include_router(export.router, prefix=CLAIM + "/export", tags=["Export"])
    return all_


def from_settings(adds_accounts: bool = False) -> FastAPI:
    engine, store = open_database(config.database_url()), FileStore(config.files_folder())
    add_from_settings(engine)
    return make_app(engine, store, adds_accounts)
