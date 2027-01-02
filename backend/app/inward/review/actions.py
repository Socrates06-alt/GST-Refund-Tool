"""What the client can do in the Review screen. Each is one change, and can be undone.

Seen is the version on the client's screen: the invoice's, or the row's for a row's own columns.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused, refuse_if
from app.inward.review import edit
from app.inward.review.bill import confirm_bill
from app.inward.review.change import Work
from app.inward.review.check_invoice import alike_key
from app.inward.review.check_row import check_row
from app.inward.review.columns import DETAILS, read_cell
from app.inward.review.correction import correct, find_correction
from app.inward.review.recheck import make_context
from app.inward.review.sheet import ADDED, SheetInvoice, SheetRow
from app.inward.review.side import INWARD
from app.inward.review.split import RatesToPick, rates_to_split
from app.inward.review.suggestions import Offer, load_offers
from app.readers.master import MasterRow
from app.review.actions import allow, is_offered, leave_out_found, take_invoice, take_row
from app.review.change import Changed
from app.review.check_details import number_finding
from app.review.correction import Part, part_to_correct
from app.review.last_check import check_all
from app.review.marks import Choice, Option
from app.setup.wording import gstin_finding, hsn_finding
from app.storage.records import Outdated
from app.storage.tables import Claim, Client, InwardInvoice

# A new answer in one of these may be saved for next time
ANSWERS = ("gstin", "name", "hsn", "category", "blocked")
# What the client enters for each item of a bill with two rates
OF_ITEM = ("rate", "hsn", "category")


@dataclass(frozen=True)
class TriedSplit:
    """The two rows as they would be, and what there is to pick from."""

    invoice: SheetInvoice
    rates: RatesToPick
    hsns: tuple[Option, ...]  # those the master has for this supplier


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
    before = replace(row)
    rows = invoice.rows if name in DETAILS else [row]
    if not edit.change_cell(invoice, row, name, typed, work.lookups(invoice)):
        return None
    if invoice.is_added and name in ("gstin", "number"):
        _join_2b(work, invoice)
    elif name in ANSWERS:
        for each in rows:
            work.save_answers(invoice, each)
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
    """The categories that can be filled with a suggestion, and where. Nothing is changed."""
    return load_offers(session, Work(session, client, claim_id).claim)


def use_suggestions(
    session: Session, client: Client, claim_id: int, picked: Mapping[str, str]
) -> Changed:
    """Fills the category of each offer picked, by the offer's key."""
    work = Work(session, client, claim_id)
    allow(bool(picked))
    offers = {offer.key: offer for offer in load_offers(session, work.claim)}
    if any(key not in offers or value != offers[key].category for key, value in picked.items()):
        raise Outdated  # the rows or the master have changed since they were shown
    chosen = [offers[key] for key in picked]
    work.save_categories([MasterRow(o.gstin, o.supplier, o.hsn, o.category) for o in chosen])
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


def try_split(
    session: Session,
    client: Client,
    claim_id: int,
    invoice_id: int,
    seen: int,
    items: Sequence[Mapping[str, str]],
) -> TriedSplit:
    """Nothing is saved."""
    return _split(Work(session, client, claim_id), invoice_id, seen, items)


def split(
    session: Session,
    client: Client,
    claim_id: int,
    invoice_id: int,
    seen: int,
    items: Sequence[Mapping[str, str]],
) -> Changed:
    """Makes two rows of an invoice with an unusual rate, one for each rate on the bill.

    It's refused until the rate, HSN and category of both are right. An error's column ends with
    the item's number, such as hsn_2.
    """
    work = Work(session, client, claim_id)
    invoice = _split(work, invoice_id, seen, items).invoice
    context = make_context(session, client, work.claim, [invoice.gstin])
    wrong = []
    for number, row in enumerate(invoice.rows, start=1):
        found = check_row(invoice, row, context)
        if not row.hsn:
            found = [hsn_finding(""), *(mark for mark in found if mark.field != "hsn")]
        wrong += [
            replace(mark, field=f"{mark.field}_{number}") for mark in found if mark.field in OF_ITEM
        ]
    refuse_if(wrong)
    for row in invoice.rows:
        work.save_answers(invoice, row)
    changed = work.finish()
    changed.row = invoice.rows[1].id
    return changed


def _split(
    work: Work, invoice_id: int, seen: int, items: Sequence[Mapping[str, str]]
) -> TriedSplit:
    invoice = take_invoice(work, invoice_id, seen)
    rates = rates_to_split(invoice)
    allow(rates is not None and is_offered(work.session, INWARD, invoice.id, Choice.SPLIT))
    for item, known in zip(items, (rates.lower, rates.higher), strict=True):
        rate, unreadable = read_cell("rate", item.get("rate", ""))
        allow(not unreadable and (rate is None or rate in known))
    lookups = work.lookups(invoice)
    edit.split_row(invoice, items, lookups)
    master = lookups.master
    hsns = tuple(Option(h, master.category(invoice.gstin, h)) for h in master.hsns(invoice.gstin))
    return TriedSplit(invoice, rates, hsns)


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
    check_all(session, INWARD, client, work.claim)
    return filled


def remove_row(session: Session, client: Client, claim_id: int, row_id: int, seen: int) -> Changed:
    work = Work(session, client, claim_id)
    invoice, row = take_row(work, row_id, seen)
    allow(row.added or is_offered(session, INWARD, invoice.id, Choice.REMOVE_ROW))
    edit.remove_row(invoice, row)
    return work.finish()


def leave_out(
    session: Session, client: Client, claim_id: int, invoice_id: int, seen: int, *, out: bool
) -> Changed:
    """Leaves the whole invoice out of 1A, or brings it back."""
    work = Work(session, client, claim_id)
    invoice = take_invoice(work, invoice_id, seen)
    allow(not invoice.is_added and invoice.left_out is not out)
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
    """A choice for the whole invoice, picked below one of its errors or notes, on any row.

    The option is the one picked, if the choice has several.
    """
    work = Work(session, client, claim_id)
    invoice = take_invoice(work, invoice_id, seen)
    allow(choice in _CHOICES and is_offered(session, INWARD, invoice.id, choice, option))
    _CHOICES[choice](work, invoice, option)
    return work.finish()


_CHOICES: dict[Choice, Callable[[Work, SheetInvoice, str], None]] = {
    Choice.USE_2B: lambda work, invoice, _: edit.use_2b_amounts(invoice),
    Choice.YES_USE_2B: lambda work, invoice, _: edit.use_2b_amounts(invoice),
    Choice.USE_BILL: lambda work, invoice, _: confirm_bill(invoice),
    Choice.KEEP_HSN: lambda work, invoice, hsn: edit.keep_hsn(invoice, hsn),
    Choice.REMOVE_MATCH: lambda work, invoice, _: edit.remove_match(invoice, work.lookups(invoice)),
    Choice.PUT_BACK_DETAILS: lambda work, invoice, _: edit.put_back_details(
        invoice, work.lookups(invoice)
    ),
}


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
