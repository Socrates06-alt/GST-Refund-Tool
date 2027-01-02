"""What follows when the client changes something in one invoice.

Everything here works on the sheet in memory. Nothing is read or saved.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from decimal import Decimal

from app.core.amounts import Amounts, made_equal, under_heads_of
from app.core.hsn import check_hsn
from app.core.money import add_up, tax_at, to_paisa
from app.core.source import Source
from app.inward.eligibility import PARTIALLY, answer_for, eligible_amount, fill_eligibility
from app.inward.from_2b import DETAIL_SOURCES, TwoBInvoice, fill_details
from app.inward.review.check_invoice import alike_key
from app.inward.review.columns import COLUMNS, DETAILS, TAXES, read_cell
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.review.split import split_amounts
from app.inward.rows import Master, find_category, make_rows
from app.lists.blocked_credit import BlockedAnswer
from app.readers.register_lines import how_many_times
from app.review.cells import put, with_value

# Clearing one of these lets the tool fill it again
FILLED_AGAIN = ("category", "total_tax", "blocked", "eligible", "eligible_itc")


@dataclass(frozen=True)
class Lookups:
    """The client's own lists."""

    master: Master
    answers: Mapping[str, BlockedAnswer]


# --- Cells --------------------------------------------------------------------------------


def change_cell(
    invoice: SheetInvoice, row: SheetRow, name: str, typed: object, lookups: Lookups
) -> bool:
    """Puts in what was typed, and works out what follows. False if nothing changed."""
    if not _type(invoice, row, name, typed, lookups):
        return False
    follow(invoice)
    join_alike(invoice)
    return True


def _type(invoice: SheetInvoice, row: SheetRow, name: str, typed: object, lookups: Lookups) -> bool:
    target = invoice if name in DETAILS else row
    value, unreadable = read_cell(name, typed)
    same = value == getattr(target, name) and unreadable == target.unreadable.get(name, "")
    confirms = name == "rate" and value is not None and not row.is_typed("rate")
    if same and not confirms:
        return False
    put(target, name, value, Source.TYPED, unreadable)
    if name in FILLED_AGAIN and not value and not unreadable and value != 0:
        target.sources.pop(name)

    if name in DETAILS:
        if name in ("gstin", "date"):  # the master and the 17(5) list depend on them
            for each in invoice.rows:
                look_up(invoice, each, lookups)
    else:
        if name in ("hsn", "category", "blocked"):
            look_up(invoice, row, lookups)
        if name in ("value", "rate") and len(invoice.rows) > 1:
            work_out_taxes(invoice, row)
        if name in ("blocked", "eligible"):
            follows = ("eligible", "eligible_itc") if name == "blocked" else ("eligible_itc",)
            for each in follows:
                _let_go(row, each)
    return True


def _let_go(row: SheetRow, name: str) -> None:
    """It's no longer as typed, so the tool fills it."""
    if row.is_typed(name):
        row.sources = with_value(row.sources, name, None)


def look_up(
    invoice: SheetInvoice, row: SheetRow, lookups: Lookups, *, only_blank: bool = False
) -> None:
    """Category and 17(5) for this HSN. What the client typed stays."""
    hsn = "" if check_hsn(row.hsn) else row.hsn
    if not row.is_typed("category") and not (only_blank and row.category):
        category, source = find_category(
            hsn, invoice.gstin, lookups.master, fixed_asset=row.fixed_asset
        )
        put(row, "category", category, source)
    if invoice.two_b and not row.is_typed("blocked") and not (only_blank and row.blocked):
        answer, source = answer_for(hsn, invoice.rate_date, lookups.answers)
        put(row, "blocked", answer or "", source)


def work_out_taxes(invoice: SheetInvoice, row: SheetRow) -> None:
    """Value × rate, as IGST or as CGST and SGST, whichever 2B has."""
    two_b = invoice.two_b
    if two_b is None or row.value is None or row.rate is None:
        return
    tax = tax_at(row.value, row.rate)
    igst = bool(two_b.amounts.igst) and not (two_b.amounts.cgst or two_b.amounts.sgst)
    half = to_paisa(tax / 2) or None
    taxes = {"igst": to_paisa(tax) or None} if igst else {"cgst": half, "sgst": half}
    for name in ("igst", "cgst", "sgst"):
        amount = taxes.get(name)
        put(row, name, amount, Source.CALCULATED if amount else None)


def follow(invoice: SheetInvoice) -> None:
    """Total tax, eligibility and its amount on every row, unless the client typed them."""
    two_b, only_row = invoice.two_b, len(invoice.rows) == 1
    for row in invoice.rows:
        if not row.is_typed("total_tax"):
            total = add_up(*(getattr(row, name) for name in TAXES))
            put(row, "total_tax", total, Source.CALCULATED)
        if two_b is None:
            continue
        answer = BlockedAnswer(row.blocked) if row.blocked else None
        total = add_up(row.total_tax)
        if not row.is_typed("eligible"):
            filled = fill_eligibility(two_b, total, answer, None, only_row=only_row)
            put(row, "eligible", filled.eligible, filled.sources.get("eligible"))
        if not row.is_typed("eligible_itc"):
            amount = eligible_amount(two_b, answer, row.eligible, total, only_row=only_row)
            put(row, "eligible_itc", *amount)


# --- Rows ---------------------------------------------------------------------------------


def add_row(invoice: SheetInvoice, after: SheetRow) -> SheetRow:
    """A blank row just below. The invoice's details are the same on all its rows."""
    row = SheetRow(added=True)
    place = next(place for place, each in enumerate(invoice.rows) if each is after)
    invoice.rows.insert(place + 1, row)
    follow(invoice)
    return row


def fill_row(
    invoice: SheetInvoice, row: SheetRow, typed: Mapping[str, object], lookups: Lookups
) -> None:
    """Puts in all the client typed for a new row. It isn't joined with another row yet."""
    for name in COLUMNS:  # in this order, as a cell can depend on those before it
        if name not in DETAILS and typed.get(name):
            _type(invoice, row, name, typed[name], lookups)
    follow(invoice)


def split_row(
    invoice: SheetInvoice, items: Sequence[Mapping[str, object]], lookups: Lookups
) -> None:
    """Its only row becomes two, one for each item, the lower rate first.

    The amounts come once both rates are picked. They count as typed, so they stay.
    """
    [row] = invoice.rows
    invoice.rows = [SheetRow(id=row.id, added=row.added), SheetRow(added=True)]
    for each, item in zip(invoice.rows, items, strict=True):
        fill_row(invoice, each, item, lookups)
    first, second = invoice.rows
    if first.rate is not None and second.rate is not None:
        parts = split_amounts(invoice.two_b.amounts, first.rate, second.rate)
        for each, part in zip(invoice.rows, parts, strict=True):
            for name, amount in asdict(part).items():
                put(each, name, amount or None, Source.TYPED if amount else None)
    follow(invoice)


def remove_row(invoice: SheetInvoice, row: SheetRow) -> None:
    invoice.rows = [each for each in invoice.rows if each is not row]
    follow(invoice)


def move_rows(added: SheetInvoice, to: SheetInvoice, lookups: Lookups) -> None:
    """The client typed the GSTIN and number of an invoice in 2B, so the rows belong to it."""
    to.rows = [*to.rows, *added.rows]
    for row in added.rows:
        look_up(to, row, lookups)
        work_out_taxes(to, row)
    added.rows = []
    follow(to)
    join_alike(to)


def join_alike(invoice: SheetInvoice) -> None:
    """Rows with the same HSN, rate and category become one, and their amounts are added."""
    if any(row.unreadable for row in invoice.rows):
        return
    kept: list[SheetRow] = []
    for row in invoice.rows:
        key = alike_key(row)
        twin = next((k for k in kept if key and alike_key(k) == key), None)
        if twin is None:
            kept.append(row)
        else:
            _join(twin, row)
    if len(kept) < len(invoice.rows):
        invoice.rows = kept
        follow(invoice)


def _join(row: SheetRow, other: SheetRow) -> None:
    amounts = ("value", *TAXES)
    if row.is_typed("total_tax") or other.is_typed("total_tax"):
        amounts = (*amounts, "total_tax")
    both_answers = row.blocked != other.blocked and row.blocked and other.blocked
    if both_answers or row.is_typed("eligible_itc") or other.is_typed("eligible_itc"):
        amounts = (*amounts, "eligible_itc")
    for name in amounts:
        given = [a for a in (getattr(row, name), getattr(other, name)) if a is not None]
        typed = row.is_typed(name) or other.is_typed(name) or name == "eligible_itc"
        source = Source.TYPED if typed else row.sources.get(name) or other.sources.get(name)
        put(row, name, add_up(*given) if given else None, source if given else None)
    if both_answers:  # some of it is blocked and some isn't
        put(row, "blocked", PARTIALLY, Source.TYPED)
        put(row, "eligible", PARTIALLY, Source.TYPED)
    row.items = list(dict.fromkeys([*row.items, *other.items]))
    row.added = row.added and other.added
    row.fixed_asset = row.fixed_asset or other.fixed_asset


# --- Choices ------------------------------------------------------------------------------


def use_2b_amounts(invoice: SheetInvoice) -> None:
    """One row gets 2B's amounts. Several, entered more than once, get their share of them."""
    two_b = invoice.two_b
    invoice.use_2b, invoice.bill_confirmed = True, []
    if len(invoice.rows) == 1:
        [row] = invoice.rows
        given = asdict(two_b.amounts) | {"cess": two_b.cess}
        if two_b.document.value is None:
            given["value"] = None
        for name, amount in given.items():
            amount = amount if amount or name == "value" else None
            put(row, name, amount, None if amount is None else Source.TWO_B)
    else:
        times = how_many_times(invoice.register_value, two_b.amounts.value)
        shares = [Amounts.of(row).times(1 / Decimal(times)) for row in invoice.rows]
        shares = made_equal([under_heads_of(one, two_b.amounts) for one in shares], two_b.amounts)
        for row, one in zip(invoice.rows, shares, strict=True):
            for name, amount in asdict(one).items():
                put(row, name, amount or None, row.sources.get(name) if amount else None)
    for row in invoice.rows:
        for name in ("total_tax", "eligible_itc"):
            _let_go(row, name)
            row.unreadable = with_value(row.unreadable, name, None)
    follow(invoice)


def keep_hsn(invoice: SheetInvoice, hsn: str) -> None:
    """The bill was entered again with another HSN, and the client picked the right one."""
    kept = next(row for row in invoice.rows if row.hsn == hsn)
    put(kept, "hsn", hsn, Source.TYPED)  # so it stays when the claim is filled again
    invoice.rows = [kept]
    use_2b_amounts(invoice)


def put_back_details(invoice: SheetInvoice, lookups: Lookups) -> None:
    for name, value in asdict(fill_details(invoice.two_b)).items():
        put(invoice, name, value, DETAIL_SOURCES.get(name))
    for row in invoice.rows:
        look_up(invoice, row, lookups)
    follow(invoice)
    join_alike(invoice)


def remove_match(invoice: SheetInvoice, lookups: Lookups) -> None:
    """It then counts as not in the register: one row, filled from 2B and the master."""
    two_b: TwoBInvoice = invoice.two_b
    invoice.match_removed, invoice.use_2b, invoice.bill_confirmed = True, False, []
    invoice.match = invoice.totals = invoice.register_value = invoice.register_tax = None
    invoice.register_number, invoice.old_rates = "", []
    [filled] = make_rows(two_b, None, None, lookups.master)
    values = asdict(filled) | {"items": [], "sources": dict(filled.sources)}
    invoice.rows = [replace(SheetRow(id=invoice.rows[0].id), **values)]
    look_up(invoice, invoice.rows[0], lookups)
    follow(invoice)


def fill_blanks(invoice: SheetInvoice, lookups: Lookups) -> int:
    """Fills cells still blank, now that the client's lists have an answer. Gives how many rows."""
    count = 0
    for row in invoice.rows:
        before = row.category, row.blocked
        look_up(invoice, row, lookups, only_blank=True)
        count += before != (row.category, row.blocked)
    if count:
        follow(invoice)
        join_alike(invoice)
    return count
