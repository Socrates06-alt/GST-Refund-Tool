"""Fills a claim's outward side from its saved files, and saves the result."""

from collections.abc import Collection
from dataclasses import asdict

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.file_kind import FileKind
from app.core.progress import Tell, tell_no_one
from app.core.side_name import SideName
from app.outward.b2c_small import small_parts
from app.outward.fill import Filled, FilledSale, fill_all
from app.outward.from_gstr1 import (
    DETAIL_SOURCES,
    SMALL_DETAILS,
    SMALL_IDENTITY,
    Details,
    Sale,
    fill_details,
)
from app.outward.hsn import Hsns
from app.outward.review.side import OUTWARD
from app.outward.review.store import TABLES
from app.outward.rows import Row
from app.readers.register_lines import usable_hsn
from app.review.fill import (
    FilledInvoice,
    Identity,
    by_identity,
    forget_changes,
    numbered,
    save_filled,
)
from app.review.last_check import check_all
from app.setup.claims import NotAllowed, get_draft
from app.setup.items import usable_items
from app.setup.upload import check_claim_files
from app.setup.uploaded_rows import list_register_items, list_sales, list_small
from app.storage.tables import Claim, ClaimFile, ClaimMonth, Client, RegisterItem


def fill_claim(session: Session, client: Client, claim_id: int, tell: Tell = tell_no_one) -> Filled:
    """Fills every document in the claim's GSTR-1s. Can be run again after any change of files.

    Documents the client has changed stay as they are, if they're still in GSTR-1.
    """
    claim = get_draft(session, client, claim_id)
    if not check_claim_files(session, client, claim).ready:
        raise NotAllowed
    before = by_identity(session, TABLES, claim)
    sales = [
        sale for pair in list_sales(session, claim) if (sale := Sale.of(*pair)).parts
    ]  # one only at 0% has no place in 1A
    identities = numbered(sale.identity for sale in sales)
    removed = {identity for identity, invoice in before.items() if invoice.match_removed}
    tell("Filling 1A", 1, 3)
    filled = fill_all(
        sales,
        small_parts(list_small(session, claim)),
        list_register_items(session, claim, FileKind.SALES),
        find_hsns(session, client, claim),
        [month.month for month in claim.months],
        leave={place for place, identity in enumerate(identities) if identity in removed},
    )
    tell("Saving the rows", 2, 3)
    to_save = [_to_save(*pair) for pair in zip(identities, filled.sales, strict=True)]
    if filled.small:
        to_save.append(_small_to_save(filled.small))
    save_filled(session, TABLES, claim, to_save, before)
    claim.needs_filling = False
    session.flush()
    forget_changes(session, SideName.OUTWARD, claim)
    tell("Checking every row", 3, 3)
    check_all(session, OUTWARD, client, claim)
    return filled


def find_hsns(session: Session, client: Client, claim: Claim) -> Hsns:
    """The client's Items, and every sales register of theirs up to this claim's last month."""
    earlier = select(ClaimMonth.claim_id).group_by(ClaimMonth.claim_id)
    earlier = earlier.having(func.max(ClaimMonth.month) <= claim.last)
    query = (
        select(RegisterItem.item, RegisterItem.hsn)
        .join(ClaimFile, ClaimFile.id == RegisterItem.file_id)
        .join(Claim, Claim.id == ClaimFile.claim_id)
        .where(
            Claim.client_id == client.id,
            ClaimFile.kind == FileKind.SALES,
            or_(Claim.id == claim.id, Claim.id.in_(earlier)),
            RegisterItem.item != "",
            RegisterItem.hsn != "",
        )
        .distinct()
    )
    lines = [(line.item, line.hsn) for line in session.execute(query) if usable_hsn(line)]
    return Hsns(usable_items(session, client), lines)


def _to_save(identity: Identity, one: FilledSale) -> FilledInvoice:
    first, register = one.entry and one.entry.items[0], one.register
    known = {
        "document_id": one.sale.document.id,
        "gstin": one.sale.document.gstin,
        "name": one.name,
        "match": one.match,
        "register_number": first.number if first else "",
        "register_gstin": first.gstin if first else "",
        "register_value": register and register.value,
        "register_tax": register and register.tax,
        "totals": one.totals,
        "old_rates": [str(rate) for rate in one.old_rates],
    }
    return _filled(identity, known, fill_details(one.sale.document), one.rows)


def _small_to_save(rows: Collection[Row]) -> FilledInvoice:
    known = {"document_id": None, "gstin": "", "name": "", "match": None, "totals": None}
    return _filled(SMALL_IDENTITY, known, SMALL_DETAILS, rows)


def _filled(
    identity: Identity, known: dict, details: Details, rows: Collection[Row]
) -> FilledInvoice:
    return FilledInvoice(
        identity,
        known,
        asdict(details) | {"sources": dict(DETAIL_SOURCES), "unreadable": {}},
        [asdict(row) | {"left_out": False} for row in rows],
    )
