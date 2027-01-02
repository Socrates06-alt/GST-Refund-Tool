"""What each side of a claim was last checked with, so it's checked again only once that changes"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "last_checks",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("side", sa.String(length=40), nullable=False),
        sa.Column("made_on", sa.Text(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.CheckConstraint("side IN ('Inward', 'Outward')", name=op.f("ck_last_checks_sidename")),
        sa.ForeignKeyConstraint(
            ["claim_id"],
            ["claims.id"],
            name=op.f("fk_last_checks_claim_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_last_checks")),
        sa.UniqueConstraint("claim_id", "side", name=op.f("uq_last_checks_claim_id_side")),
    )


def downgrade() -> None:
    op.drop_table("last_checks")
