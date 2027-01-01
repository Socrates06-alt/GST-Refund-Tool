"""The Items list in the client box: the HSN of each item the client was asked about."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused, refuse_if
from app.core.hsn import clean_hsn
from app.core.text import clean_text
from app.readers.register_lines import item_key
from app.setup.wording import hsn_finding
from app.storage.records import check_version, get_own
from app.storage.tables import Claim, Client, ItemHsn

ALREADY_LISTED = Finding("Already in the list", "Change the HSN in that row instead", "item")


def check_item(item: str, hsn: str, others: set[str]) -> list[Finding]:
    """The others are the keys of the other rows."""
    findings = []
    if not item:
        findings.append(Finding("Item missing", "Type the item's name", "item"))
    elif item_key(item) in others:
        findings.append(ALREADY_LISTED)
    if finding := hsn_finding(hsn):
        findings.append(finding)
    return findings


def list_items(session: Session, client: Client) -> list[ItemHsn]:
    query = select(ItemHsn).where(ItemHsn.client_id == client.id)
    return list(session.scalars(query.order_by(ItemHsn.key)))


def save_item(
    session: Session,
    client: Client,
    item: object,
    hsn: object,
    *,
    change: tuple[int, int] | None = None,
    found_in: Claim | None = None,
) -> ItemHsn:
    """Adds an item, or changes one. A change needs the row's id and the version seen."""
    item, hsn = clean_text(item), clean_hsn(hsn)
    entry = get_own(session, ItemHsn, client.id, change[0]) if change else None
    if entry:
        check_version(entry, change[1])
    others = {other.key for other in list_items(session, client) if other is not entry}
    refuse_if(check_item(item, hsn, others))
    if entry is None:
        entry = ItemHsn(client_id=client.id, first_found_in=found_in and found_in.id)
    try:
        with session.begin_nested():
            entry.item, entry.key, entry.hsn = item, item_key(item), hsn
            session.add(entry)
    except IntegrityError:  # the same item was added at the same moment
        raise Refused(ALREADY_LISTED) from None
    return entry


def remove_item(session: Session, client: Client, item_id: int, seen: int) -> None:
    """After this, its HSN is asked again."""
    entry = get_own(session, ItemHsn, client.id, item_id)
    check_version(entry, seen)
    session.delete(entry)
    session.flush()
