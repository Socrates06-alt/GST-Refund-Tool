"""The outward master in the client box: the HSN of each item the client sells.

Typed rows are saved only when they're right. Uploaded ones are kept with their errors, for the
client to correct, and aren't used until then.
"""

from collections import defaultdict
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused, refuse_if
from app.core.hsn import check_hsn, clean_hsn
from app.core.text import clean_text
from app.readers.items import read_items
from app.readers.register_lines import item_key
from app.readers.table import UnreadCell
from app.setup.wording import hsn_finding
from app.storage.records import check_version, get_own
from app.storage.tables import Claim, Client, ItemHsn

ALREADY_LISTED = Finding("Already in the list", "Change the HSN in that row instead", "item")
ITEM_MISSING = Finding("Item missing", "Type the item's name", "item")
TWO_HSNS = Finding("Two HSNs", "Keep the row with the right HSN, and remove the others", "hsn")


def check_item(item: str, hsn: str, others: set[str]) -> list[Finding]:
    """The others are the keys of the other rows."""
    findings = []
    if not item:
        findings.append(ITEM_MISSING)
    elif item_key(item) in others:
        findings.append(ALREADY_LISTED)
    if finding := hsn_finding(hsn):
        findings.append(finding)
    return findings


def check_items(rows: Sequence[ItemHsn]) -> list[list[Finding]]:
    """What's wrong with each row of the list, in the same order."""
    hsns = defaultdict(set)
    for row in rows:
        if not check_hsn(row.hsn):
            hsns[row.key].add(row.hsn)
    findings = []
    for row in rows:
        found = check_item(row.item, row.hsn, set())
        findings.append(found or ([TWO_HSNS] if len(hsns[row.key]) > 1 else []))
    return findings


def list_items(session: Session, client: Client) -> list[ItemHsn]:
    query = select(ItemHsn).where(ItemHsn.client_id == client.id)
    return list(session.scalars(query.order_by(ItemHsn.key, ItemHsn.id)))


def usable_items(session: Session, client: Client) -> dict[str, str]:
    """The HSN of each item without an error, by the item's key."""
    rows = list_items(session, client)
    return {
        row.key: row.hsn for row, found in zip(rows, check_items(rows), strict=True) if not found
    }


def upload_items(session: Session, client: Client, content: bytes) -> tuple[UnreadCell, ...]:
    """Adds the file's rows to the list. Rows already there stay as they are.

    Gives the cells that couldn't be read. A file that can't be used raises a FileError.
    """
    file = read_items(content)
    present = {(row.key, row.hsn) for row in list_items(session, client)}
    for item, hsn in file.rows:
        same = (item_key(item), hsn)
        if same not in present:
            present.add(same)
            session.add(ItemHsn(client_id=client.id, item=item, key=same[0], hsn=hsn))
    session.flush()
    return file.unread


def save_item(
    session: Session,
    client: Client,
    item: object,
    hsn: object,
    *,
    change: tuple[int, int] | None = None,
    found_in: Claim | None = None,
) -> ItemHsn:
    """Adds an item, or changes one. A change needs the row's id and the version seen.

    One found in a claim is added even if the list has the item with a wrong HSN.
    """
    item, hsn = clean_text(item), clean_hsn(hsn)
    entry = get_own(session, ItemHsn, client.id, change[0]) if change else None
    if entry:
        check_version(entry, change[1])
    others = {
        other.key
        for other in list_items(session, client)
        if other is not entry and not (found_in and check_hsn(other.hsn))
    }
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
