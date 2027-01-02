"""The outward sheet, for the shared review."""

from app.core.side_name import SideName
from app.outward.from_gstr1 import SupplyType
from app.outward.review.columns import AMOUNTS, COLUMNS, DETAILS
from app.outward.review.recheck import clashing, recheck
from app.outward.review.store import TABLES
from app.outward.review.suggestions import count_suggested
from app.review.side import Side
from app.storage.tables import ItemHsn, OutwardInvoice, OutwardRow

_AMOUNTS = ("rate", *AMOUNTS)

OUTWARD = Side(
    name=SideName.OUTWARD,
    tables=TABLES,
    columns=COLUMNS,
    details=DETAILS,
    recheck=recheck,
    clashing=clashing,
    saved_in={"Items": ItemHsn},
    searched=(
        OutwardInvoice.number,
        OutwardInvoice.name,
        OutwardInvoice.gstin,
        OutwardRow.hsn,
    ),
    left_out=OutwardInvoice.left_out | OutwardRow.left_out,
    alone=OutwardInvoice.supply_type == SupplyType.B2C_SMALL,
    count_suggested=count_suggested,
    with_field={
        "value": _AMOUNTS,
        "igst": _AMOUNTS,
        "cgst": _AMOUNTS,
        "sgst": _AMOUNTS,
        "rate": ("value",),
    },
    with_name={"Duplicate row": _AMOUNTS},
)
