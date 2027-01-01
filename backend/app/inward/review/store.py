"""The inward sheet in the database."""

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inward.review.sheet import SheetInvoice, SheetRow
from app.review.side import Tables
from app.storage.tables import Claim, ClaimFile, InwardInvoice, InwardRow, TwoBDocument


def _attach_documents(session: Session, claim: Claim, invoices: Collection[SheetInvoice]) -> None:
    ids = {invoice.document_id for invoice in invoices if invoice.document_id}
    query = (
        select(TwoBDocument, ClaimFile.month)
        .join(ClaimFile, ClaimFile.id == TwoBDocument.file_id)
        .where(TwoBDocument.id.in_(ids))
    )
    documents = {document.id: (document, month) for document, month in session.execute(query)}
    for invoice in invoices:
        invoice.document = documents.get(invoice.document_id)


TABLES = Tables(InwardInvoice, InwardRow, SheetInvoice, SheetRow, _attach_documents)
