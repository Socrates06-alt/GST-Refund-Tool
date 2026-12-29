"""The 17(5) list in the client box: the client's own answers, each used until changed."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.core.finding import Finding, Refused, refuse_if
from app.core.hsn import clean_hsn
from app.core.text import clean_text
from app.lists.blocked_credit import BlockedAnswer, items_to_ask
from app.setup.wording import BLOCKED_OR_NOT, hsn_finding
from app.storage.records import check_version, get_own
from app.storage.tables import BlockedCreditAnswer, Claim, Client

ALREADY_LISTED = Finding("Already in the list", "Change the answer in that row instead", "hsn")


def check_answer(hsn: str, answer: BlockedAnswer | None, others: set[str]) -> list[Finding]:
    """The others are the HSNs of the other rows."""
    findings = []
    if finding := hsn_finding(hsn):
        findings.append(finding)
    elif hsn in others:
        findings.append(ALREADY_LISTED)
    if answer is None:
        findings.append(Finding("Answer missing", BLOCKED_OR_NOT, "answer"))
    return findings


def list_answers(session: Session, client: Client) -> list[BlockedCreditAnswer]:
    query = select(BlockedCreditAnswer).where(BlockedCreditAnswer.client_id == client.id)
    return list(session.scalars(query.order_by(BlockedCreditAnswer.hsn)))


def save_answer(
    session: Session,
    client: Client,
    hsn: object,
    answer: BlockedAnswer | None,
    item: object = "",
    *,
    change: tuple[int, int] | None = None,
    found_in: Claim | None = None,
) -> BlockedCreditAnswer:
    """Adds an answer, or changes one. A change needs the row's id and the version seen."""
    hsn, item = clean_hsn(hsn), clean_text(item)
    entry = get_own(session, BlockedCreditAnswer, client.id, change[0]) if change else None
    if entry:
        check_version(entry, change[1])
    others = {other.hsn for other in list_answers(session, client) if other is not entry}
    refuse_if(check_answer(hsn, answer, others))
    if entry is None:
        entry = BlockedCreditAnswer(client_id=client.id, first_found_in=found_in and found_in.id)
    try:
        with session.begin_nested():
            entry.hsn, entry.answer = hsn, answer
            entry.item = item or _usual_item(hsn)
            session.add(entry)
    except IntegrityError:  # the same HSN was added at the same moment
        raise Refused(ALREADY_LISTED) from None
    return entry


def remove_answer(session: Session, client: Client, answer_id: int, seen: int) -> None:
    """After this, the HSN is asked again if it's on the built-in list. If not, it's No."""
    entry = get_own(session, BlockedCreditAnswer, client.id, answer_id)
    check_version(entry, seen)
    session.delete(entry)
    session.flush()


def _usual_item(hsn: str) -> str:
    return "; ".join(item.item for item in items_to_ask(hsn, today_in_india()))
