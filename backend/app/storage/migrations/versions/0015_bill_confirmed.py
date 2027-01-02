"""The amounts of 1A and 2B when the client confirmed that 2B is wrong"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "inward_invoices",
        sa.Column("bill_confirmed", postgresql.JSONB(), nullable=False, server_default="[]"),
    )
    op.alter_column("inward_invoices", "bill_confirmed", server_default=None)


def downgrade() -> None:
    op.drop_column("inward_invoices", "bill_confirmed")
