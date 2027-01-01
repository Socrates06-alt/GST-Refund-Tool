from datetime import date

from app.setup.claims import set_months, start_claim
from app.setup.upload import add_file
from tests.samples import sales

TODAY = date(2025, 6, 15)


def claim_for(session, client, *months):
    """A draft for these months, without uploading their 2Bs."""
    claim = start_claim(session, client)
    set_months(session, claim, months)
    return claim


def add_outward(session, store, client, claim_id, month=sales.MARCH):
    """A GSTR-1 and a sales register with nothing to correct, for tests of the inward side."""
    for name, content in sales.files_of(month, client.gstin).items():
        add_file(session, store, client, claim_id, name, content)
