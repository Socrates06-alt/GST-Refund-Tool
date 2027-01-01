"""Compares GSTR-3B with the portal's other files, and on Export with the finished 1A too.

A difference is only shown. No row is changed to match 3B, and the client can go on.
"""

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from functools import partial

from sqlalchemy.orm import Session

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.core.file_kind import FileKind
from app.core.money import ZERO, agree, to_paisa
from app.core.side_name import SideName
from app.export.reversals import HEADS, SETS
from app.export.summary import Totals, sign, totals_of
from app.inward.eligibility import smaller_reduction
from app.inward.from_2b import SUPPLY_TYPES, TwoBInvoice
from app.inward.review.sheet import SheetInvoice as InwardInvoice
from app.inward.review.sheet import SheetRow as InwardRow
from app.inward.review.store import TABLES as INWARD
from app.lists.blocked_credit import BlockedAnswer
from app.outward.from_gstr1 import Sale
from app.outward.review.store import TABLES as OUTWARD
from app.readers import gstr_3b
from app.readers.gstr_3b import TAXES
from app.review.store import load_sheet
from app.setup.uploaded_rows import list_documents, list_sales, list_small
from app.storage.tables import Claim, ClaimFile

OTHER_ITC = "ITC on all other purchases"
REVERSE_CHARGE_ITC = "ITC claimed on reverse charge"
REVERSE_CHARGE_VALUE = "Taxable value under reverse charge"
REVERSE_CHARGE_TAX = "Tax payable under reverse charge"
REVERSED = "ITC reversed under section 17(5)"
SALES_VALUE = "Taxable value of sales"
SALES_TAX = "Tax on sales"

# The row of 3B that each line is compared with, and whether it's the value or the taxes
_LINES = {
    SideName.INWARD: {
        OTHER_ITC: (gstr_3b.OTHER_ITC, False),
        REVERSE_CHARGE_ITC: (gstr_3b.REVERSE_CHARGE_ITC, False),
        REVERSE_CHARGE_VALUE: (gstr_3b.REVERSE_CHARGE, True),
        REVERSE_CHARGE_TAX: (gstr_3b.REVERSE_CHARGE, False),
        REVERSED: (gstr_3b.REVERSED_BY_RULES, False),
    },
    SideName.OUTWARD: {
        SALES_VALUE: (gstr_3b.SALES, True),
        SALES_TAX: (gstr_3b.SALES, False),
    },
}
_FILES = {SideName.INWARD: FileKind.TWO_B, SideName.OUTWARD: FileKind.GSTR_1}
_HEADS = dict(zip(TAXES, ("Integrated Tax", "Central Tax", "State/UT Tax", "Cess"), strict=True))


@dataclass(frozen=True)
class AtHead:
    name: str
    in_3b: Decimal
    in_file: Decimal | None  # in 2B or GSTR-1. None if they can't tell it
    in_1a: Decimal | None  # None until 1A is finished
    agrees: bool


@dataclass(frozen=True)
class Line:
    name: str
    row: str  # of 3B, such as "4(A)(5)"
    in_3b: Decimal
    in_file: Decimal | None
    in_1a: Decimal | None
    agrees: bool  # 3B with 1A, or with the file until 1A is finished. Within ₹1, in every tax
    heads: tuple[AtHead, ...]  # none for a taxable value


@dataclass(frozen=True)
class SideCheck:
    side: SideName
    file: str  # "2B" or "GSTR-1"
    lines: tuple[Line, ...]


@dataclass(frozen=True)
class MonthCheck:
    month: str
    sides: tuple[SideCheck, ...]


type _Found = dict[str, Totals]  # by the name of its line
type _Sides = dict[SideName, Mapping[Month, _Found]]


# --- The two comparisons ------------------------------------------------------------------


def compare_files(
    session: Session, claim: Claim, files: Sequence[ClaimFile], wrong: Collection[int]
) -> list[MonthCheck]:
    """Each 3B with that month's 2B and GSTR-1, as soon as they're uploaded."""
    return _compare(session, claim, [file for file in files if file.id not in wrong])


def compare_1a(
    session: Session, claim: Claim, files: Sequence[ClaimFile], is_finished: bool
) -> list[MonthCheck]:
    """The same, and with 1A beside them once it has no errors."""
    in_1a = partial(_in_1a, session, claim, files) if is_finished else None
    return _compare(session, claim, files, in_1a)


def _compare(
    session: Session,
    claim: Claim,
    files: Sequence[ClaimFile],
    in_1a: Callable[[], _Sides] | None = None,
) -> list[MonthCheck]:
    returns = _by_month(files)
    if not returns:
        return []
    there = {(file.kind, file.month) for file in files}
    filed = _in_files(session, claim, files, returns)
    ours = in_1a() if in_1a else None
    return [
        MonthCheck(
            str(month),
            tuple(
                SideCheck(
                    side,
                    "2B" if kind is FileKind.TWO_B else kind.value,
                    _lines(side, rows, filed[side][month], ours[side][month] if ours else None),
                )
                for side, kind in _FILES.items()
                if (kind, month) in there
            ),
        )
        for month, rows in returns.items()
    ]


def _in_files(
    session: Session, claim: Claim, files: Sequence[ClaimFile], returns: Collection[Month]
) -> _Sides:
    months = {file.id: file.month for file in files}
    inward: dict[Month, _Found] = defaultdict(lambda: defaultdict(Totals))
    for document, month in list_documents(session, claim):
        if month in returns and document.file_id in months:
            _add_2b(inward[month], TwoBInvoice.of(document, month))
    return {SideName.INWARD: inward, SideName.OUTWARD: _in_gstr1(session, claim, months)}


def _in_1a(session: Session, claim: Claim, files: Sequence[ClaimFile]) -> _Sides:
    inward: dict[Month, _Found] = defaultdict(lambda: defaultdict(Totals))
    for invoice in load_sheet(session, INWARD, claim).values():
        if not invoice.left_out:
            _add_1a(inward[invoice.two_b.month], invoice)
    months = {file.id: file.month for file in files}
    return {SideName.INWARD: inward, SideName.OUTWARD: _in_outward_1a(session, claim, months)}


def reversals_of(claim: Claim, files: Sequence[ClaimFile]) -> dict[str, str] | None:
    """The two reversal lines the utility wants, added up. None if a month has no 3B."""
    returns = _by_month(files)
    if not claim.months or any(month.month not in returns for month in claim.months):
        return None
    names = dict(zip(SETS, (gstr_3b.REVERSED_BY_RULES, gstr_3b.REVERSED_OTHERS), strict=True))
    return {
        f"{group}.{head}": str(
            sum((Decimal(returns[m.month][name][tax]) for m in claim.months), ZERO)
        )
        for group, name in names.items()
        for head, tax in zip(HEADS, TAXES, strict=True)
    }


def _by_month(files: Iterable[ClaimFile]) -> dict[Month, Mapping]:
    found = [file for file in files if file.kind is FileKind.GSTR_3B and not file.error_name]
    return {file.month: file.figures for file in sorted(found, key=lambda file: file.month)}


def _lines(side: SideName, rows: Mapping, filed: _Found, ours: _Found | None) -> tuple[Line, ...]:
    return tuple(
        _line(
            name,
            row,
            is_value,
            rows[row],
            None if name == REVERSED else filed[name],
            ours[name] if ours is not None else None,
        )
        for name, (row, is_value) in _LINES[side].items()
        if name != REVERSED or ours is not None  # 2B can't tell it
    )


def _line(
    name: str,
    row: str,
    is_value: bool,
    in_3b: Mapping[str, str],
    filed: Totals | None,
    ours: Totals | None,
) -> Line:
    def part(title: str, field: str) -> AtHead:
        said = Decimal(in_3b[field])
        in_file, in_1a = (one and to_paisa(getattr(one, field)) for one in (filed, ours))
        with_this = in_file if in_1a is None else in_1a
        return AtHead(title, said, in_file, in_1a, agree(said, with_this))

    if is_value:
        whole = part(name, "value")
        return Line(name, row, whole.in_3b, whole.in_file, whole.in_1a, whole.agrees, ())
    heads = tuple(part(title, tax) for tax, title in _HEADS.items())
    return Line(
        name,
        row,
        sum((head.in_3b for head in heads), ZERO),
        sum((head.in_file for head in heads), ZERO) if filed else None,
        sum((head.in_1a for head in heads), ZERO) if ours else None,
        all(head.agrees for head in heads),
        heads,
    )


# --- Inward -------------------------------------------------------------------------------


def _add_2b(found: _Found, invoice: TwoBInvoice) -> None:
    """Every invoice of the sheets the tool reads, even of a type that isn't used in 1A."""
    cess = invoice.cess or ZERO
    amounts = Totals(*invoice.amounts.each, cess, invoice.amounts.tax + cess)
    times = -1 if invoice.type is DocumentType.CREDIT_NOTE else 1
    share = ZERO if invoice.document.itc_available is False else _share_reduced(invoice)
    _add(found, bool(invoice.document.reverse_charge), amounts, times, share)


def _add_1a(found: _Found, invoice: InwardInvoice) -> None:
    times = sign(invoice.document_type)
    share = _share_reduced(invoice.two_b) if _has_itc(invoice) else ZERO
    is_reverse_charge = invoice.supply_type == SUPPLY_TYPES[True]
    for row in invoice.rows:
        amounts = totals_of([row])
        _add(found, is_reverse_charge, amounts, times, share)
        blocked = _share_blocked(row, amounts.total_tax * share)
        found[REVERSED] = found[REVERSED].plus(amounts, times * share * blocked)


def _add(
    found: _Found, is_reverse_charge: bool, amounts: Totals, times: int, share: Decimal
) -> None:
    """`share` is how much of the tax 3B has as ITC."""
    if is_reverse_charge:
        for name in (REVERSE_CHARGE_VALUE, REVERSE_CHARGE_TAX):
            found[name] = found[name].plus(amounts, times)
    name = REVERSE_CHARGE_ITC if is_reverse_charge else OTHER_ITC
    found[name] = found[name].plus(amounts, times * share)


def _share_reduced(invoice: TwoBInvoice) -> Decimal:
    """Less than 1 for a credit note of which the client declared a smaller reduction."""
    smaller = smaller_reduction(invoice)
    tax = invoice.amounts.tax + (invoice.cess or ZERO)
    return Decimal(1) if smaller is None or not tax else smaller / tax


def _has_itc(invoice: InwardInvoice) -> bool:
    """If 2B doesn't say it, the client has picked it."""
    said = invoice.document[0].itc_available
    if said is not None:
        return said
    return not all(r.eligible == "No" and r.blocked == BlockedAnswer.NO for r in invoice.rows)


def _share_blocked(row: InwardRow, itc: Decimal) -> Decimal:
    if row.blocked == BlockedAnswer.YES:
        return Decimal(1)
    if row.blocked == BlockedAnswer.PARTIALLY and itc:
        return max(1 - (row.eligible_itc or ZERO) / itc, ZERO)
    return ZERO


# --- Outward ------------------------------------------------------------------------------


def _in_gstr1(session: Session, claim: Claim, months: Mapping[int, Month]) -> dict[Month, _Found]:
    """Without what's at 0%, which 3B has in another row."""
    by_month: dict[Month, Totals] = defaultdict(Totals)
    for document, lines in list_sales(session, claim):
        if document.file_id in months:
            parts = Sale.of(document, lines).parts
            amounts = _of_parts(parts)
            month = months[document.file_id]
            by_month[month] = by_month[month].plus(amounts, sign(document.type or ""))
    for month, amounts in _small_by_month(session, claim, months).items():
        by_month[month] = by_month[month].plus(amounts)
    return _as_lines(by_month)


def _in_outward_1a(
    session: Session, claim: Claim, months: Mapping[int, Month]
) -> dict[Month, _Found]:
    by_month: dict[Month, Totals] = defaultdict(Totals)
    filed = _small_by_month(session, claim, months)
    for invoice in load_sheet(session, OUTWARD, claim).values():
        amounts = totals_of(invoice.used_rows)
        if not invoice.is_small:
            month = months[invoice.document.document.file_id]
            by_month[month] = by_month[month].plus(amounts, sign(invoice.document_type))
            continue
        # 1A has one B2C-Small for the whole claim. What the client changed in it goes to the
        # last month that has any, as its rows don't say their month
        for month, its in filed.items():
            by_month[month] = by_month[month].plus(its)
            amounts = amounts.plus(its, -1)
        last = max(filed)
        by_month[last] = by_month[last].plus(amounts)
    return _as_lines(by_month)


def _small_by_month(
    session: Session, claim: Claim, months: Mapping[int, Month]
) -> dict[Month, Totals]:
    found: dict[Month, Totals] = defaultdict(Totals)
    for one in list_small(session, claim):
        if one.file_id in months and one.rate != 0:
            found[months[one.file_id]] = found[months[one.file_id]].plus(totals_of([one]))
    return found


def _of_parts(parts: Iterable) -> Totals:
    found = Totals()
    for part in parts:
        cess = part.cess or ZERO
        found = found.plus(Totals(*part.amounts.each, cess, part.amounts.tax + cess))
    return found


def _as_lines(by_month: Mapping[Month, Totals]) -> dict[Month, _Found]:
    found: dict[Month, _Found] = defaultdict(lambda: defaultdict(Totals))
    for month, amounts in by_month.items():
        found[month] |= {SALES_VALUE: amounts, SALES_TAX: amounts}
    return found
