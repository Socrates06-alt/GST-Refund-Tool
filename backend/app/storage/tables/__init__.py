"""Every table."""

from app.storage.tables.accounts import Account, SignIn
from app.storage.tables.base import Base
from app.storage.tables.changes import Change
from app.storage.tables.checks import LastCheck
from app.storage.tables.claims import Claim, ClaimMonth, ClaimStatus
from app.storage.tables.clients import BlockedCreditAnswer, Client, Filing, ItemHsn, MasterEntry
from app.storage.tables.exports import ExportedFile
from app.storage.tables.inward import InwardInvoice, InwardRow
from app.storage.tables.jobs import Failure, Job, JobKind, JobStatus
from app.storage.tables.outward import OutwardInvoice, OutwardRow
from app.storage.tables.uploads import (
    ClaimFile,
    Gstr1Document,
    Gstr1Line,
    Gstr1Small,
    RegisterItem,
    TwoBDocument,
)

__all__ = [
    "Account",
    "Base",
    "BlockedCreditAnswer",
    "Change",
    "Claim",
    "ClaimFile",
    "ClaimMonth",
    "ClaimStatus",
    "Client",
    "ExportedFile",
    "Failure",
    "Filing",
    "Gstr1Document",
    "Gstr1Line",
    "Gstr1Small",
    "InwardInvoice",
    "InwardRow",
    "ItemHsn",
    "Job",
    "JobKind",
    "JobStatus",
    "LastCheck",
    "MasterEntry",
    "OutwardInvoice",
    "OutwardRow",
    "RegisterItem",
    "SignIn",
    "TwoBDocument",
]
