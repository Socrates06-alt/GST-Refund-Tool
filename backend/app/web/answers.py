"""How every error reaches the screens: its name, its one line, and the cell it's about."""

import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from starlette.exceptions import HTTPException

from app.core.explain import explain
from app.core.finding import Finding, Refused
from app.readers.errors import FileError
from app.review.cells import NotAnOption
from app.setup.accounts import NotSignedIn
from app.setup.claims import NotAllowed
from app.storage.database import action
from app.storage.records import NotFound, Outdated
from app.storage.tables import Failure

NOT_SIGNED_IN = Finding("Signed out", "Sign in again")
NOT_FOUND = Finding("Not found", "Go back and open it again")
NOT_NOW = Finding("Can't be done now", "The claim has changed. Open it again")
OUTDATED = Finding("Changed by someone else", "See the new value, then change it again")
WENT_WRONG = Finding("Something went wrong", "Your saved work is safe. Try again")
NOT_UNDERSTOOD = Finding("Something went wrong", "Refresh the page and try again")

log = logging.getLogger("gst")


class Error(BaseModel):
    name: str
    line: str
    field: str = ""
    why: str = ""  # what it means, for an error in a sheet


class Errors(BaseModel):
    errors: list[Error]
    reference: int | None = None  # only if the tool itself broke, to find the details


def findings_of(error: Exception) -> tuple[int, list[Finding]] | None:
    """The status and what the client reads. None if the tool itself broke."""
    match error:
        case Refused():
            return 422, list(error.findings)
        case FileError():
            return 422, [error.finding]
        case NotSignedIn():
            return 401, [NOT_SIGNED_IN]
        case NotFound():
            return 404, [NOT_FOUND]
        case Outdated():
            return 409, [OUTDATED]
        case NotAllowed():
            return 409, [NOT_NOW]
        case NotAnOption() | RequestValidationError():  # the screen sent it wrongly
            return 400, [NOT_UNDERSTOOD]
    return None


def save_failure(engine: Engine, place: str, error: Exception) -> int | None:
    """Keeps the details for repair, and gives their number."""
    details = "".join(traceback.format_exception(error))
    log.error("%s\n%s", place, details)
    try:
        with action(engine) as session:
            failure = Failure(place=place, details=details)
            session.add(failure)
            session.flush()
            return failure.id
    except Exception:  # the database itself may be what broke. It's in the log
        log.exception("the failure couldn't be saved")
        return None


def answer_errors(app: FastAPI) -> None:
    for kind in (
        Refused, FileError, NotSignedIn, NotFound, Outdated, NotAllowed, NotAnOption,
        RequestValidationError,
    ):  # fmt: skip
        app.add_exception_handler(kind, _known)
    app.add_exception_handler(HTTPException, _no_such_page)
    app.add_exception_handler(Exception, _broke)


def _known(request: Request, error: Exception) -> JSONResponse:
    return _answer(*findings_of(error))


def _no_such_page(request: Request, error: HTTPException) -> JSONResponse:
    return _answer(error.status_code, [NOT_UNDERSTOOD])


def _broke(request: Request, error: Exception) -> JSONResponse:
    place = f"{request.method} {request.url.path}"
    return _answer(500, [WENT_WRONG], save_failure(request.app.state.engine, place, error))


def _answer(status: int, findings: list[Finding], reference: int | None = None) -> JSONResponse:
    errors = [
        Error(name=f.name, line=f.line, field=f.field, why=f.why or explain(f.name))
        for f in findings
    ]
    return JSONResponse(Errors(errors=errors, reference=reference).model_dump(), status)
