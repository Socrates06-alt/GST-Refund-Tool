"""Screen 1, Clients."""

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused, refuse_if
from app.core.gstin import check_gstin, clean_gstin
from app.core.problems import Problem
from app.core.text import clean_text
from app.setup.claims import remove_all_claims
from app.storage.file_store import FileStore
from app.storage.records import NotFound
from app.storage.tables import (
    BlockedCreditAnswer,
    Claim,
    ClaimMonth,
    Client,
    Filing,
    ItemHsn,
    MasterEntry,
)

_GSTIN_FINDINGS = {
    Problem.MISSING: Finding("GSTIN missing", "Type all 15 characters", "gstin"),
    Problem.INVALID: Finding("GSTIN invalid", "It must look like 32AAAAA0001A1Z5", "gstin"),
    Problem.MISTYPED: Finding("GSTIN mistyped", "Correct it from the GST certificate", "gstin"),
}


def check_client(name: str, gstin: str, filing: Filing) -> list[Finding]:
    findings = []
    if not name:
        findings.append(Finding("Name missing", "Type the GST name", "name"))
    if problem := check_gstin(gstin):
        findings.append(_GSTIN_FINDINGS[problem])
    if filing is not Filing.MONTHLY:
        findings.append(
            Finding("Can't be added yet", "Only clients who file monthly can be added", "filing")
        )
    return findings


def add_client(session: Session, name: str, gstin: str, filing: Filing) -> Client:
    client = Client(name=clean_text(name), gstin=clean_gstin(gstin), filing=filing)
    findings = check_client(client.name, client.gstin, filing)
    if existing := _find(session, client.gstin):
        findings.append(_already_added(existing))
    refuse_if(findings)
    try:
        with session.begin_nested():
            session.add(client)
    except IntegrityError:  # the same client was added at the same moment
        existing = _find(session, client.gstin)
        if existing is None:
            raise
        raise Refused(_already_added(existing)) from None
    return client


def _find(session: Session, gstin: str) -> Client | None:
    return session.scalar(select(Client).where(Client.gstin == gstin))


def _already_added(client: Client) -> Finding:
    return Finding("Already added", f"Open {client.name} from the list", "gstin")


def get_client(session: Session, client_id: int) -> Client:
    client = session.get(Client, client_id)
    if client is None:
        raise NotFound
    return client


def remove_client(session: Session, store: FileStore, client: Client) -> None:
    """With everything kept for them: claims and their files, and the lists of the client box."""
    remove_all_claims(session, store, client)
    for table in (MasterEntry, BlockedCreditAnswer, ItemHsn):
        session.execute(delete(table).where(table.client_id == client.id))
    session.execute(delete(Client).where(Client.id == client.id))


def list_clients(session: Session, search: str = "") -> list[tuple[Client, Claim | None]]:
    """Every client by name, with their latest claim. A search looks in the name and GSTIN."""
    text = clean_text(search)
    columns = (Client.name, Client.gstin)
    wanted = or_(*(column.icontains(text, autoescape=True) for column in columns))
    latest = (
        select(ClaimMonth.client_id, ClaimMonth.claim_id)
        .ext(distinct_on(ClaimMonth.client_id))
        .order_by(ClaimMonth.client_id, ClaimMonth.month.desc())
        .subquery()
    )
    rows = session.execute(
        select(Client, Claim)
        .outerjoin(latest, latest.c.client_id == Client.id)
        .outerjoin(Claim, Claim.id == latest.c.claim_id)
        .where(wanted)
        .order_by(Client.name, Client.id)
    )
    return [(client, claim) for client, claim in rows]
