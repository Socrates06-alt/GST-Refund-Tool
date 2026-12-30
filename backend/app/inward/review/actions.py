"""What the client can do in the Review screen. Each is one change, and can be undone.

Seen is the version on the client's screen: the invoice's, or the row's for a row's own columns.
"""

from collections.abc import Callable, Mapping

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused, refuse_if
from app.inward.review import edit
from app.inward.review.change import Changed, Work
from app.inward.review.check_details import number_finding
from app.inward.review.check_invoice import alike_key
from app.inward.review.check_row import check_row
from app.inward.review.columns import DETAILS, read_cell
from app.inward.review.marks import Choice
from app.inward.review.recheck import make_context, recheck
from app.inward.review.sheet import ADDED, SheetInvoice, SheetRow
from app.setup.claims import NotAllowed
from app.setup.wording import gstin_finding, hsn_finding
from app.storage.records import NotFound, check_version
from app.storage.tables import Claim, Client, InwardInvoice, InwardRow

# A new answer in one of these may be saved for next time
ANSWERS = ("gstin", "name", "hsn", "category", "blocked")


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
    invoice, row = _take(work, row_id, seen, of_invoice=name in DETAILS)
    rows = invoice.rows if name in DETAILS else [row]
    if not edit.change_cell(invoice, row, name, typed, work.lookups(invoice)):
        return None
    if invoice.is_added and name in ("gstin", "number"):
        _join_2b(work, invoice)
    elif name in ANSWERS:
        for each in rows:
            work.save_answers(invoice, each)
    return work.finish()


def try_row(
    session: Session,
    client: Client,
    claim_id: int,
    typed: Mapping[str, str],
    invoice_id: int | None = None,
) -> tuple[SheetInvoice, SheetRow] | None:
    """The new row as it would be, with what the tool fills. Nothing is saved.

    None until the GSTIN and number are of an invoice in 2B.
    """
    return _new_row(Work(session, client, claim_id), typed, invoice_id)


def add_row(
    session: Session,
    client: Client,
    claim_id: int,
    typed: Mapping[str, str],
    invoice_id: int | None = None,
) -> Changed:
    """Adds an item to an invoice in 2B. It's refused until every cell of it is right."""
    work = Work(session, client, claim_id)
    made = _new_row(work, typed, invoice_id)
    if made is None:
        raise Refused(*_why_no_invoice(work, typed))
    invoice, row = made
    wrong = check_row(invoice, row, make_context(session, client, work.claim, [invoice.gstin]))
    if not row.hsn:
        wrong = [hsn_finding(""), *(mark for mark in wrong if mark.field != "hsn")]
    refuse_if(wrong)
    key = alike_key(row)
    edit.join_alike(invoice)
    work.save_answers(invoice, row)
    changed = work.finish()
    changed.row = next(each.id for each in invoice.rows if alike_key(each) == key)
    changed.joined = not any(each is row for each in invoice.rows)
    return changed


def _new_row(
    work: Work, typed: Mapping[str, str], invoice_id: int | None
) -> tuple[SheetInvoice, SheetRow] | None:
    invoice = _invoice_typed(work, typed, invoice_id)
    if invoice is None:
        return None
    row = edit.add_row(invoice, invoice.rows[-1])
    edit.fill_row(invoice, row, typed, work.lookups(invoice))
    return invoice, row


def _invoice_typed(
    work: Work, typed: Mapping[str, str], invoice_id: int | None
) -> SheetInvoice | None:
    """The one the client had clicked, while its GSTIN and number are still those typed."""
    wanted = SheetInvoice(gstin=_read(typed, "gstin"), number=_read(typed, "number"))
    for invoice in work.take([invoice_id]) if invoice_id else ():
        same = (invoice.gstin, invoice.number.upper()) == (wanted.gstin, wanted.number.upper())
        if same and not invoice.left_out and not invoice.is_added:
            return invoice
    return find_2b(work, wanted)


def _read(typed: Mapping[str, str], name: str) -> str:
    return read_cell(name, typed.get(name, ""))[0]


def _why_no_invoice(work: Work, typed: Mapping[str, str]) -> list[Finding]:
    gstin, number = _read(typed, "gstin"), _read(typed, "number")
    found = [gstin_finding(gstin, work.client.gstin), number_finding(number)]
    if found := [finding for finding in found if finding]:
        return found
    if find_2b(work, SheetInvoice(gstin=gstin, number=number), left_out=True):
        return [Finding("Left out", "Bring this invoice back first", "number")]
    return [Finding("Not in 2B", "Correct the GSTIN and number", "number")]


def recheck_all(session: Session, client: Client, claim_id: int) -> int:
    """Fills what the client's lists have by now, then checks every row. Gives how many it filled.

    Each change is checked at once anyway. This is for what changed elsewhere, such as the master.
    """
    work = Work(session, client, claim_id)
    filled = work.fill_from_lists()
    if filled:
        work.finish()
    recheck(session, client, work.claim)
    return filled


def remove_row(session: Session, client: Client, claim_id: int, row_id: int, seen: int) -> Changed:
    work = Work(session, client, claim_id)
    invoice, row = _take(work, row_id, seen)
    _allow(row.added or _is_offered(session, invoice, Choice.REMOVE_ROW))
    edit.remove_row(invoice, row)
    return work.finish()


def leave_out(
    session: Session, client: Client, claim_id: int, invoice_id: int, seen: int, *, out: bool
) -> Changed:
    """Leaves the whole invoice out of 1A, or brings it back."""
    work = Work(session, client, claim_id)
    invoice = _take_invoice(work, invoice_id, seen)
    _allow(not invoice.is_added and invoice.left_out is not out)
    invoice.left_out = out
    return work.finish()


def choose(
    session: Session,
    client: Client,
    claim_id: int,
    invoice_id: int,
    seen: int,
    choice: Choice,
    option: str = "",
) -> Changed:
    """A choice for the whole invoice, picked below one of its errors or notes.

    The option is the one picked, if the choice has several.
    """
    work = Work(session, client, claim_id)
    invoice = _take_invoice(work, invoice_id, seen)
    _allow(choice in _CHOICES and _is_offered(session, invoice, choice, option))
    _CHOICES[choice](work, invoice, option)
    return work.finish()


_CHOICES: dict[Choice, Callable[[Work, SheetInvoice, str], None]] = {
    Choice.USE_2B: lambda work, invoice, _: edit.use_2b_amounts(invoice),
    Choice.YES_USE_2B: lambda work, invoice, _: edit.use_2b_amounts(invoice),
    Choice.KEEP_HSN: lambda work, invoice, hsn: edit.keep_hsn(invoice, hsn),
    Choice.REMOVE_MATCH: lambda work, invoice, _: edit.remove_match(invoice, work.lookups(invoice)),
    Choice.PUT_BACK_DETAILS: lambda work, invoice, _: edit.put_back_details(
        invoice, work.lookups(invoice)
    ),
}


def _is_offered(session: Session, invoice: SheetInvoice, choice: Choice, option: str = "") -> bool:
    """Only what the last check offered on one of its rows."""
    query = select(InwardRow.errors, InwardRow.notes).where(InwardRow.invoice_id == invoice.id)
    marks = [mark for errors, notes in session.execute(query) for mark in (*errors, *notes)]
    if option:
        return any(
            mark.get("pick") == choice and option in [one["value"] for one in mark["options"]]
            for mark in marks
        )
    return any(choice in mark.get("choices", ()) for mark in marks)


def _take(
    work: Work, row_id: int, seen: int | None = None, *, of_invoice: bool = False
) -> tuple[SheetInvoice, SheetRow]:
    record = work.session.scalar(
        select(InwardRow)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardRow.id == row_id, InwardInvoice.claim_id == work.claim.id)
    )
    if record is None:
        raise NotFound
    if seen is not None and not of_invoice:
        check_version(record, seen)
    if of_invoice:
        invoice = _take_invoice(work, record.invoice_id, seen)
    else:
        [invoice] = work.take([record.invoice_id])
    return invoice, next(row for row in invoice.rows if row.id == row_id)


def _take_invoice(work: Work, invoice_id: int, seen: int) -> SheetInvoice:
    record = work.session.get(InwardInvoice, invoice_id)
    if record is None or record.claim_id != work.claim.id:
        raise NotFound
    check_version(record, seen)
    [invoice] = work.take([invoice_id])
    return invoice


def _join_2b(work: Work, added: SheetInvoice) -> None:
    """Once the GSTIN and number are of an invoice in 2B, the rows become that invoice's."""
    if target := find_2b(work, added):
        edit.move_rows(added, target, work.lookups(target))


def join_added_rows(session: Session, client: Client, claim: Claim) -> None:
    """After new files, a row not in 2B may be of an invoice that's now in it.

    Only older drafts can have such rows, as a new row must be of an invoice in 2B.
    """
    query = select(InwardInvoice.id).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.identity[0].astext == ADDED
    )
    if ids := set(session.scalars(query)):
        work = Work(session, client, claim.id)
        for invoice in work.take(ids):
            _join_2b(work, invoice)
        work.finish()


def find_2b(work: Work, added: SheetInvoice, *, left_out: bool = False) -> SheetInvoice | None:
    """If an invoice and a note have the same number, the client's type of document decides."""
    if not (added.gstin and added.number):
        return None
    query = (
        select(InwardInvoice.id)
        .where(
            InwardInvoice.claim_id == work.claim.id,
            InwardInvoice.gstin == added.gstin,
            func.upper(InwardInvoice.number) == added.number.upper(),
            InwardInvoice.identity[0].astext != ADDED,
            InwardInvoice.left_out == left_out,
        )
        .order_by(InwardInvoice.document_type != added.document_type, InwardInvoice.position)
        .limit(1)
    )
    found = work.session.scalar(query)
    return work.take([found])[0] if found else None


def _allow(allowed: bool) -> None:
    if not allowed:
        raise NotAllowed
