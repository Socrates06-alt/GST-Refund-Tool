"""a file that's neither a 2B nor a register"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("claim_files", "kind", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM claim_files WHERE kind IS NULL")
    op.alter_column("claim_files", "kind", nullable=False)
