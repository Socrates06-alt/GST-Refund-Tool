"""What the client can do in the outward sheet. Each is one change, and can be undone.

Seen is the version on the client's screen: the document's, or the row's for a row's own columns.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.core.finding import Finding, Refused, refuse_if
from app.core.source import Source
from app.outward.review import edit
from app.outward.review.change import Work
from app.outward.review.check_invoice import alike_key
from app.outward.review.check_row import Context, check_row
from app.outward.review.columns import DETAILS, read_cell
from app.outward.review.correction import correct, find_correction
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.review.side import OUTWARD
from app.outward.review.suggestions import Offer, Suggestions, load_suggestions
from app.readers.register_lines import item_key
from app.review.actions import allow, is_offered, leave_out_found, take_invoice, take_row
from app.review.change import Changed
from app.review.check_details import number_finding
from app.review.correction import Part, part_to_correct
from app.review.last_check import check_all
from app.review.marks import Choice
from app.setup.wording import hsn_finding
from app.storage.records import Outdated
from app.storage.tables import Client, OutwardInvoice


def change_cell(
    session: Session,
    client: Client,
    claim_id: int,
    row_id: int,
    seen: int,
    name: str,
    typed: object,
) -> Changed | None:
    """None if what was typed is already there."""
    work = Work(session, client, claim_id)
    invoice, row = take_row(work, row_id, seen, of_invoice=name in DETAILS)
    allow(not (invoice.is_small and name in DETAILS))  # the utility wants them as they are
    before = replace(row)
    was_blank = not row.hsn
    answer = SheetRow(items=row.items)
    if not edit.change_cell(invoice, row, name, typed):
        return None
    if name == "hsn" and was_blank:
        answer.hsn = read_cell(name, typed)[0]
        work.save_answer(answer)
    return _finish(work, invoice, before, row, name)


def accept_correction(
    session: Session, client: Client, claim_id: int, row_id: int, seen: int, part: Part
) -> Changed:
    """Corrects the rate or the tax as suggested. It's worked out again, from the same row."""
    work = Work(session, client, claim_id)
    invoice, row = take_row(work, row_id, seen)
    correction = find_correction(invoice, row, part)
    allow(correction is not None)
    correct(invoice, row, correction)
    return work.finish()


def _finish(
    work: Work, invoice: SheetInvoice, before: SheetRow, row: SheetRow, name: str
) -> Changed:
    """With what to correct too, unless the row was joined with another one."""
    changed = work.finish()
    part = part_to_correct(before, row, name)
    if part and any(each is row for each in invoice.rows):
        changed.correction = find_correction(invoice, row, part)
    return changed


def list_offers(session: Session, client: Client, claim_id: int) -> list[Offer]:
    """What can be filled with a suggestion, and where. Nothing is changed."""
    return load_suggestions(session, Work(session, client, claim_id).claim).offers()


def use_suggestions(
    session: Session, client: Client, claim_id: int, picked: Mapping[str, str]
) -> Changed:
    """Fills the HSN picked for each offer, by the offer's key."""
    work = Work(session, client, claim_id)
    suggestions = load_suggestions(session, work.claim)
    offers = {offer.key: offer for offer in suggestions.offers()}
    allow(bool(picked))
    if any(key not in offers or hsn not in offers[key].hsns for key, hsn in picked.items()):
        raise Outdated  # the rows have changed since they were shown
    answers = {
        item_key(offers[key].item): (offers[key].item, hsn)
        for key, hsn in picked.items()
        if offers[key].item
    }
    of_rows = {
        blank.row_id: (blank.invoice_id, picked[f"row {blank.row_id}"])
        for blank in suggestions.blanks
        if f"row {blank.row_id}" in picked
    }
    for invoice in work.take({invoice_id for invoice_id, _ in of_rows.values()}):
        for row in invoice.rows:
            if row.id in of_rows:
                edit.fill_hsn(row, of_rows[row.id][1], Source.TYPED)
        edit.join_alike(invoice)
    work.save_answers(answers)
    return work.finish()


def try_row(
    session: Session,
    client: Client,
    claim_id: int,
    typed: Mapping[str, str],
    invoice_id: int | None = None,
) -> tuple[SheetInvoice, SheetRow] | None:
    """The new row as it would be, with its taxes. Nothing is saved.

    None until the number is of a document in GSTR-1.
    """
    work = Work(session, client, claim_id)
    invoice = _invoice_typed(work, typed, invoice_id)
    return invoice and (invoice, edit.add_row(invoice, typed))


def add_row(
    session: Session,
    client: Client,
    claim_id: int,
    typed: Mapping[str, str],
    invoice_id: int | None = None,
) -> Changed:
    """Adds an item to a document in GSTR-1. It's refused until every cell of it is right."""
    work = Work(session, client, claim_id)
    invoice = _invoice_typed(work, typed, invoice_id)
    if invoice is None:
        raise Refused(*_why_no_invoice(work, typed))
    row = edit.add_row(invoice, typed)
    context = Context(work.claim.last, today_in_india(), Suggestions((), ()))
    wrong = check_row(invoice, row, context)
    if not row.hsn:
        wrong = [hsn_finding(""), *(mark for mark in wrong if mark.field != "hsn")]
    refuse_if(wrong)
    key = alike_key(row)
    edit.join_alike(invoice)
    changed = work.finish()
    changed.row = next(each.id for each in invoice.rows if alike_key(each) == key)
    changed.joined = not any(each is row for each in invoice.rows)
    return changed


def _invoice_typed(
    work: Work, typed: Mapping[str, str], invoice_id: int | None
) -> SheetInvoice | None:
    """The one the client had clicked, while its number and type are still those typed."""
    number, document_type = (_read(typed, name) for name in ("number", "document_type"))
    if not number:
        return None
    for invoice in work.take([invoice_id]) if invoice_id else ():
        same = invoice.number.upper() == number.upper()
        if same and not invoice.left_out and document_type in ("", invoice.document_type):
            return invoice
    return _find(work, number, document_type)


def _read(typed: Mapping[str, str], name: str) -> str:
    return read_cell(name, typed.get(name, ""))[0]


def _find(
    work: Work, number: str, document_type: str, *, left_out: bool = False
) -> SheetInvoice | None:
    """If an invoice and a note have the same number, the client must have picked the type."""
    query = select(OutwardInvoice.id).where(
        OutwardInvoice.claim_id == work.claim.id,
        func.upper(OutwardInvoice.number) == number.upper(),
        OutwardInvoice.left_out == left_out,
    )
    if document_type:
        query = query.where(OutwardInvoice.document_type == document_type)
    found = work.session.scalars(query.order_by(OutwardInvoice.position).limit(1)).first()
    return work.take([found])[0] if found else None


def _why_no_invoice(work: Work, typed: Mapping[str, str]) -> list[Finding]:
    number, document_type = (_read(typed, name) for name in ("number", "document_type"))
    if finding := number_finding(number):
        return [finding]
    if _find(work, number, document_type, left_out=True):
        return [Finding("Left out", "Bring this invoice back first", "number")]
    return [Finding("Not in GSTR-1", "Correct the number", "number")]


def recheck_all(session: Session, client: Client, claim_id: int) -> int:
    """Fills what Items has by now, then checks every row. Gives how many it filled."""
    work = Work(session, client, claim_id)
    filled = work.fill_from_lists()
    if filled:
        work.finish()
    check_all(session, OUTWARD, client, work.claim)
    return filled


def remove_row(session: Session, client: Client, claim_id: int, row_id: int, seen: int) -> Changed:
    work = Work(session, client, claim_id)
    invoice, row = take_row(work, row_id, seen)
    allow(len(invoice.rows) > 1)
    allow(row.added or is_offered(session, OUTWARD, invoice.id, Choice.REMOVE_ROW))
    invoice.rows = [each for each in invoice.rows if each is not row]
    return work.finish()


def leave_out(
    session: Session, client: Client, claim_id: int, invoice_id: int, seen: int, *, out: bool
) -> Changed:
    """Leaves the whole document out of 1A, or brings it back."""
    work = Work(session, client, claim_id)
    invoice = take_invoice(work, invoice_id, seen)
    allow(not invoice.is_small and invoice.left_out is not out)
    invoice.left_out = out
    return work.finish()


def leave_out_all(
    session: Session,
    client: Client,
    claim_id: int,
    statuses: Sequence[str],
    search: str,
    count: int,
) -> Changed:
    """Every invoice with any of these errors, as one change."""
    return leave_out_found(Work(session, client, claim_id), statuses, search, count)


def leave_out_row(
    session: Session, client: Client, claim_id: int, row_id: int, seen: int, *, out: bool
) -> Changed:
    """B2C-Small has no documents of its own, so its rows are left out one by one."""
    work = Work(session, client, claim_id)
    invoice, row = take_row(work, row_id, seen)
    allow(invoice.is_small and row.left_out is not out)
    row.left_out = out
    edit.join_alike(invoice)
    return work.finish()


def choose(
    session: Session,
    client: Client,
    claim_id: int,
    invoice_id: int,
    seen: int,
    choice: Choice,
    option: str = "",
    row_id: int | None = None,
) -> Changed:
    """A choice picked below one of the errors or notes of this row. Seen is the document's."""
    work = Work(session, client, claim_id)
    invoice = take_invoice(work, invoice_id, seen)
    row = next((row for row in invoice.rows if row.id == row_id), None)
    allow(row is not None and choice in _CHOICES)
    allow(is_offered(session, OUTWARD, invoice.id, choice, option, row_id=row.id))
    _CHOICES[choice](invoice, row)
    return work.finish()


_CHOICES: dict[Choice, Callable[[SheetInvoice, SheetRow], None]] = {
    Choice.USE_GSTR1: edit.use_gstr1_amounts,
    Choice.REMOVE_MATCH: lambda invoice, _: edit.remove_match(invoice),
    Choice.PUT_BACK_GSTR1: lambda invoice, _: edit.put_back_details(invoice),
}
