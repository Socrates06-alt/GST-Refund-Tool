"""a bill entered any number of times in the register, and not only twice"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OLD, NEW = "Entered twice", "Entered more than once"


def upgrade() -> None:
    # A draft with such a bill is filled again when it's opened. What the client typed stays
    op.execute(
        sa.text(
            "UPDATE claims SET needs_filling = true WHERE status = 'Draft' AND id IN ("
            "SELECT claim_id FROM inward_invoices "
            "WHERE totals IN (:old, 'Doesn''t add up') AND NOT use_2b)"
        ).bindparams(old=OLD)
    )
    _rename(OLD, NEW)


def downgrade() -> None:
    for name in ("Repeat removed", "Entered with another HSN", NEW):
        _rename(name, OLD)


def _rename(old: str, new: str) -> None:
    op.execute(
        sa.text("UPDATE inward_invoices SET totals = :new WHERE totals = :old").bindparams(
            old=old, new=new
        )
    )
    # For Undo
    op.execute(
        sa.text("UPDATE changes SET before = replace(before::text, :old, :new)::jsonb").bindparams(
            old=f'"totals": "{old}"', new=f'"totals": "{new}"'
        )
    )
