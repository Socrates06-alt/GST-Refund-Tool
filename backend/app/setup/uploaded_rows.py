"""What's inside the uploaded files: reading it, saving it, and giving it to each side."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import date

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core.dates import Month, financial_year
from app.core.file_kind import FileKind
from app.readers.errors import (
    FileError,
    cannot_read_gstr_1,
    cannot_read_gstr_3b,
    not_a_gstr_1,
    not_a_gstr_3b,
)
from app.readers.excel import Sheets, open_sheets
from app.readers.gstr1 import RateLine, is_gstr_1_file, read_gstr_1
from app.readers.gstr_2b import read_gstr_2b
from app.readers.gstr_3b import is_pdf, read_gstr_3b
from app.readers.kind import tell_kind
from app.readers.register import HEADINGS, SALES_HEADINGS, read_register
from app.storage.tables import (
    Base,
    Claim,
    ClaimFile,
    Gstr1Document,
    Gstr1Line,
    Gstr1Small,
    RegisterItem,
    TwoBDocument,
)

type Rows = Mapping[type[Base], Sequence]  # as the readers give them, by their table

# For a file that's nothing the tool knows, in the place of one of these
_CANNOT_READ = {FileKind.GSTR_1: cannot_read_gstr_1, FileKind.GSTR_3B: cannot_read_gstr_3b}
_NOT_THIS = {FileKind.GSTR_1: not_a_gstr_1, FileKind.GSTR_3B: not_a_gstr_3b}

_LINE = tuple(field.name for field in fields(RateLine))


# --- Reading ------------------------------------------------------------------------------


def read_file(file: ClaimFile, content: bytes, place: FileKind | None = None) -> Rows:
    """Fills in what the file says of itself, and gives its rows."""
    if is_gstr_1_file(content):
        file.kind = FileKind.GSTR_1
        return _read_gstr_1(file, content)
    if is_pdf(content):
        file.kind = FileKind.GSTR_3B
        return _read_gstr_3b(file, content)
    try:
        sheets = open_sheets(content)
    except FileError:
        if place in _CANNOT_READ:
            raise _CANNOT_READ[place]() from None
        raise
    try:
        file.kind = tell_kind(sheets, place)
    except FileError:
        if place in _NOT_THIS:
            raise _NOT_THIS[place]() from None
        raise
    return _read_2b(file, sheets) if file.kind is FileKind.TWO_B else _read_register(file, sheets)


def _read_2b(file: ClaimFile, sheets: Sheets) -> Rows:
    result = read_gstr_2b(sheets, file.name)
    file.month, file.gstin = result.month, result.gstin
    file.other_sheets = dict(result.other_sheets)
    file.amendments = _plain(result.amendments)
    file.unread = _plain(result.unread)
    return {TwoBDocument: result.documents}


def _read_gstr_1(file: ClaimFile, content: bytes) -> Rows:
    result = read_gstr_1(content)
    file.month, file.gstin = result.month, result.gstin
    file.other_tables = [asdict(one) | {"value": str(one.value)} for one in result.others]
    file.amendments = _plain(result.amendments)
    file.unread = _plain(result.unread)
    file.figures = {hsn: str(value) for hsn, value in result.by_hsn.items()}
    return {Gstr1Document: result.documents, Gstr1Small: result.small}


def _read_gstr_3b(file: ClaimFile, content: bytes) -> Rows:
    result = read_gstr_3b(content)
    file.month, file.gstin, file.figures = result.month, result.gstin, dict(result.rows)
    return {}


def _read_register(file: ClaimFile, sheets: Sheets) -> Rows:
    headings = SALES_HEADINGS if file.kind is FileKind.SALES else HEADINGS
    result = read_register(sheets, headings)
    file.fingerprint = result.fingerprint
    file.unread = _plain(result.unread)
    return {RegisterItem: result.items}


def _plain(found: Sequence) -> list[dict]:
    """To be saved as text. Only dates aren't text or numbers already."""
    return [
        {k: v.isoformat() if isinstance(v, date) else v for k, v in asdict(one).items()}
        for one in found
    ]


# --- Saving -------------------------------------------------------------------------------


def save_rows(session: Session, file: ClaimFile, rows: Rows) -> None:
    for table, found in rows.items():
        if not found:
            continue
        values = [asdict(row) | {"file_id": file.id} for row in found]
        if table is not Gstr1Document:
            session.execute(insert(table), values)
            continue
        lines = [one.pop("lines") for one in values]
        returning = insert(table).returning(table.id, sort_by_parameter_order=True)
        ids = session.scalars(returning, values).all()
        of_documents = [
            line | {"document_id": document_id}
            for document_id, each in zip(ids, lines, strict=True)
            for line in each
        ]
        if of_documents:
            session.execute(insert(Gstr1Line), of_documents)


# --- Giving it back -----------------------------------------------------------------------


@dataclass(frozen=True)
class DocumentsIn:
    """What the upload rules need to know of a file's documents."""

    documents: frozenset[tuple]  # what makes each one the same, even in another file
    latest_date: date | None


def documents_in(session: Session, file: ClaimFile) -> DocumentsIn:
    if file.kind is FileKind.GSTR_3B:  # a month has only one
        return DocumentsIn(frozenset({(file.kind,)}), None)
    table = Gstr1Document if file.kind is FileKind.GSTR_1 else TwoBDocument
    found = session.execute(
        select(table.type, table.gstin, table.number, table.date).where(table.file_id == file.id)
    ).all()
    documents = {
        (row.type, row.gstin, row.number.upper(), financial_year(row.date))
        for row in found
        if row.number and row.date
    }
    if file.kind is FileKind.GSTR_1:
        of_file = select(Gstr1Small).where(Gstr1Small.file_id == file.id)
        documents |= {
            ("B2C-Small", total.place, *(getattr(total, name) for name in _LINE))
            for total in session.scalars(of_file)
        }
    latest = max((row.date for row in found if row.date), default=None)
    return DocumentsIn(frozenset(documents), latest)


def list_documents(session: Session, claim: Claim) -> list[tuple[TwoBDocument, Month]]:
    """Every row of the claim's 2Bs with its month, in the order of 1A.

    The order doesn't depend on which file was uploaded first.
    """
    table = TwoBDocument
    query = (
        select(table, ClaimFile.month)
        .join(ClaimFile, ClaimFile.id == table.file_id)
        .where(ClaimFile.claim_id == claim.id)
        .order_by(ClaimFile.month, table.sheet, table.row, table.gstin, table.number)
    )
    return [(document, month) for document, month in session.execute(query)]


def list_sales(session: Session, claim: Claim) -> list[tuple[Gstr1Document, list[Gstr1Line]]]:
    """Every document of the claim's GSTR-1s with its lines, in the order of 1A."""
    table = Gstr1Document
    of_claim = (
        select(table)
        .join(ClaimFile, ClaimFile.id == table.file_id)
        .where(ClaimFile.claim_id == claim.id)
    )
    order = ClaimFile.month, table.section, table.row, table.gstin, table.number
    documents = session.scalars(of_claim.order_by(*order)).all()
    lines = lines_of(session, of_claim.with_only_columns(table.id))
    return [(document, lines[document.id]) for document in documents]


def lines_of(session: Session, documents: object) -> Mapping[int, list[Gstr1Line]]:
    """By document. Those wanted are given by their ids, or by a query for them."""
    query = select(Gstr1Line).where(Gstr1Line.document_id.in_(documents)).order_by(Gstr1Line.id)
    lines = defaultdict(list)
    for line in session.scalars(query):
        lines[line.document_id].append(line)
    return lines


def list_small(session: Session, claim: Claim) -> list[Gstr1Small]:
    """GSTR-1's totals of the sales without a GSTIN."""
    query = (
        select(Gstr1Small)
        .join(ClaimFile, ClaimFile.id == Gstr1Small.file_id)
        .where(ClaimFile.claim_id == claim.id)
        .order_by(ClaimFile.month, Gstr1Small.row, Gstr1Small.id)
    )
    return list(session.scalars(query))


def list_register_items(session: Session, claim: Claim, kind: FileKind) -> list[RegisterItem]:
    """Every line of its purchase or sales registers, in an order not set by the uploads."""
    query = (
        select(RegisterItem)
        .join(ClaimFile, ClaimFile.id == RegisterItem.file_id)
        .where(ClaimFile.claim_id == claim.id, ClaimFile.kind == kind)
        .order_by(ClaimFile.fingerprint, RegisterItem.row)
    )
    return list(session.scalars(query))
