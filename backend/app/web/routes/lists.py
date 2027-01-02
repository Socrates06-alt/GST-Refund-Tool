"""Screen 2, Client box: the master, the 17(5) list and the items."""

from dataclasses import asdict

from fastapi import APIRouter, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.category import read_category
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.text import clean_name
from app.lists.blocked_credit import BlockedAnswer
from app.readers.master import MasterRow
from app.setup.blocked_credit import list_answers, remove_answer, save_answer
from app.setup.items import check_items, list_items, remove_item, save_item, upload_items
from app.setup.master import (
    add_typed,
    change_master,
    list_master,
    remove_from_master,
    upload_master,
)
from app.storage.tables import BlockedCreditAnswer, Claim, Client, ItemHsn
from app.web.answers import Error
from app.web.needs import Box, read_upload
from app.web.shapes import Seen, Shape, as_error

router = APIRouter()


# --- Master -------------------------------------------------------------------------------


class TypedMasterRow(BaseModel):
    gstin: str = ""
    name: str = ""
    hsn: str = ""
    category: str = ""

    def clean(self) -> MasterRow:
        return MasterRow(
            clean_gstin(self.gstin),
            clean_name(self.name),
            clean_hsn(self.hsn),
            read_category(self.category) or self.category,
        )


class ChangedMasterRow(TypedMasterRow, Seen):
    pass


class MasterShape(Shape):
    id: int
    version: int
    gstin: str
    name: str
    hsn: str
    category: str
    errors: list[Error] = Field([])


class Unread(BaseModel):
    """A cell of the file counted as blank."""

    sheet: str
    row: int
    column: str
    text: str


class UploadedMaster(BaseModel):
    rows: list[MasterShape]
    counted_as_blank: list[Unread]


def _master(session: Session, client: Client) -> list[MasterShape]:
    return [
        MasterShape.model_validate(entry).model_copy(
            update={"errors": [as_error(f, getattr(entry, f.field)) for f in found]}
        )
        for entry, found in list_master(session, client)
    ]


@router.get("/master")
def show_master(box: Box) -> list[MasterShape]:
    with box() as (session, client):
        return _master(session, client)


@router.post("/master", status_code=201)
def add_master_row(box: Box, row: TypedMasterRow) -> list[MasterShape]:
    with box() as (session, client):
        add_typed(session, client, row.clean())
        return _master(session, client)


@router.post("/master/file")
def upload_master_file(box: Box, file: UploadFile) -> UploadedMaster:
    content = read_upload(file)
    with box() as (session, client):
        unread = upload_master(session, client, content)
        session.flush()
        return UploadedMaster(
            rows=_master(session, client), counted_as_blank=[Unread(**asdict(u)) for u in unread]
        )


@router.put("/master/{entry_id}")
def change_master_row(box: Box, entry_id: int, row: ChangedMasterRow) -> list[MasterShape]:
    with box() as (session, client):
        change_master(session, client, entry_id, row.seen, row.clean())
        return _master(session, client)


@router.delete("/master/{entry_id}")
def remove_master_row(box: Box, entry_id: int, seen: int) -> list[MasterShape]:
    with box() as (session, client):
        remove_from_master(session, client, entry_id, seen)
        return _master(session, client)


# --- 17(5) list ---------------------------------------------------------------------------


class TypedAnswer(BaseModel):
    hsn: str = ""
    item: str = ""
    answer: BlockedAnswer | None = None


class ChangedAnswer(TypedAnswer, Seen):
    pass


class AnswerShape(Shape):
    id: int
    version: int
    hsn: str
    item: str
    answer: BlockedAnswer
    first_found_in: str = ""  # the claim's months


def _first_found_in(session: Session, entry: BlockedCreditAnswer | ItemHsn) -> str:
    claim = session.get(Claim, entry.first_found_in) if entry.first_found_in else None
    return claim.title if claim else ""


def _answer(session: Session, entry: BlockedCreditAnswer) -> AnswerShape:
    return AnswerShape(
        id=entry.id,
        version=entry.version,
        hsn=entry.hsn,
        item=entry.item,
        answer=entry.answer,
        first_found_in=_first_found_in(session, entry),
    )


@router.get("/blocked-credit")
def show_answers(box: Box) -> list[AnswerShape]:
    with box() as (session, client):
        return [_answer(session, entry) for entry in list_answers(session, client)]


@router.post("/blocked-credit", status_code=201)
def add_answer(box: Box, typed: TypedAnswer) -> AnswerShape:
    with box() as (session, client):
        entry = save_answer(session, client, typed.hsn, typed.answer, typed.item)
        return _answer(session, entry)


@router.put("/blocked-credit/{answer_id}")
def change_answer(box: Box, answer_id: int, typed: ChangedAnswer) -> AnswerShape:
    with box() as (session, client):
        change = (answer_id, typed.seen)
        entry = save_answer(session, client, typed.hsn, typed.answer, typed.item, change=change)
        return _answer(session, entry)


@router.delete("/blocked-credit/{answer_id}", status_code=204)
def remove_blocked_answer(box: Box, answer_id: int, seen: int) -> None:
    with box() as (session, client):
        remove_answer(session, client, answer_id, seen)


# --- Items --------------------------------------------------------------------------------


class TypedItem(BaseModel):
    item: str = ""
    hsn: str = ""


class ChangedItem(TypedItem, Seen):
    pass


class ItemShape(BaseModel):
    id: int
    version: int
    item: str
    hsn: str
    first_found_in: str  # the claim's months
    errors: list[Error] = Field([])


class UploadedItems(BaseModel):
    rows: list[ItemShape]
    counted_as_blank: list[Unread]


def _items(session: Session, client: Client) -> list[ItemShape]:
    entries = list_items(session, client)
    return [
        _item(session, entry).model_copy(
            update={"errors": [as_error(f, getattr(entry, f.field)) for f in found]}
        )
        for entry, found in zip(entries, check_items(entries), strict=True)
    ]


def _item(session: Session, entry: ItemHsn) -> ItemShape:
    return ItemShape(
        id=entry.id,
        version=entry.version,
        item=entry.item,
        hsn=entry.hsn,
        first_found_in=_first_found_in(session, entry),
    )


@router.get("/items")
def show_items(box: Box) -> list[ItemShape]:
    with box() as (session, client):
        return _items(session, client)


@router.post("/items/file")
def upload_items_file(box: Box, file: UploadFile) -> UploadedItems:
    content = read_upload(file)
    with box() as (session, client):
        unread = upload_items(session, client, content)
        return UploadedItems(
            rows=_items(session, client), counted_as_blank=[Unread(**asdict(u)) for u in unread]
        )


@router.post("/items", status_code=201)
def add_item(box: Box, typed: TypedItem) -> ItemShape:
    with box() as (session, client):
        return _item(session, save_item(session, client, typed.item, typed.hsn))


@router.put("/items/{item_id}")
def change_item(box: Box, item_id: int, typed: ChangedItem) -> ItemShape:
    with box() as (session, client):
        change = (item_id, typed.seen)
        entry = save_item(session, client, typed.item, typed.hsn, change=change)
        return _item(session, entry)


@router.delete("/items/{item_id}", status_code=204)
def remove_saved_item(box: Box, item_id: int, seen: int) -> None:
    with box() as (session, client):
        remove_item(session, client, item_id, seen)
