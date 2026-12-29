from datetime import date

from app.setup.claims import set_months, start_claim

TODAY = date(2025, 6, 15)


def claim_for(session, client, *months):
    """A draft for these months, without uploading their 2Bs."""
    claim = start_claim(session, client)
    set_months(session, claim, months)
    return claim
