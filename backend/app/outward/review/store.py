"""The outward sheet in the database."""

from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.outward.b2c_small import small_parts
from app.outward.from_gstr1 import Sale
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.review.side import Tables
from app.setup.uploaded_rows import lines_of, list_small
from app.storage.tables import Claim, Gstr1Document, OutwardInvoice, OutwardRow


def _attach(session: Session, claim: Claim, invoices: Collection[SheetInvoice]) -> None:
    ids = {invoice.document_id for invoice in invoices if invoice.document_id}
    lines = lines_of(session, ids) if ids else {}
    query = select(Gstr1Document).where(Gstr1Document.id.in_(ids))
    sales = {one.id: Sale.of(one, lines[one.id]) for one in session.scalars(query)} if ids else {}
    for invoice in invoices:
        if invoice.is_small:
            invoice.document = small_parts(list_small(session, claim))
        else:
            invoice.document = sales.get(invoice.document_id)


TABLES = Tables(OutwardInvoice, OutwardRow, SheetInvoice, SheetRow, _attach)
