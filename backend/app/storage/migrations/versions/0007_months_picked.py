"""a claim whose months the client picked"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    column = sa.Column("months_picked", sa.Boolean(), server_default=sa.false(), nullable=False)
    op.add_column("claims", column)


def downgrade() -> None:
    op.drop_column("claims", "months_picked")
