"""Where on the screen each file was uploaded, so its error is shown there"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

KINDS = ("GSTR-2B", "Purchase register", "GSTR-1", "Sales register", "GSTR-3B")


def upgrade() -> None:
    kinds = sa.Enum(*KINDS, name="place", native_enum=False, length=40, create_constraint=True)
    op.add_column("claim_files", sa.Column("place", kinds, nullable=True))
    op.add_column("claim_files", sa.Column("place_month", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("claim_files", "place_month")
    op.drop_column("claim_files", "place")
