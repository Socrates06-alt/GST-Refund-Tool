"""Screen 1, Clients."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.setup.clients import add_client, get_client, list_clients, remove_client
from app.storage.tables import Client, Filing
from app.web.needs import Act, Box, Store
from app.web.shapes import ClaimShape, Shape, claim_shape

router = APIRouter()


class NewClient(BaseModel):
    name: str = ""
    gstin: str = ""
    filing: Filing = Filing.MONTHLY


class ClientShape(Shape):
    id: int
    name: str
    gstin: str
    filing: Filing
    latest_claim: ClaimShape | None = None


def _shape(client: Client) -> ClientShape:
    return ClientShape.model_validate(client)


@router.get("")
def list_all(act: Act, search: str = "") -> list[ClientShape]:
    with act() as session:
        return [
            _shape(client).model_copy(update={"latest_claim": claim_shape(claim)})
            for client, claim in list_clients(session, search)
        ]


@router.post("", status_code=201)
def add(act: Act, new: NewClient) -> ClientShape:
    with act() as session:
        return _shape(add_client(session, new.name, new.gstin, new.filing))


@router.get("/{client_id}")
def show(act: Act, client_id: int) -> ClientShape:
    with act() as session:
        return _shape(get_client(session, client_id))


@router.delete("/{client_id}", status_code=204)
def remove(box: Box, store: Store) -> None:
    with box() as (session, client):
        remove_client(session, store, client)
