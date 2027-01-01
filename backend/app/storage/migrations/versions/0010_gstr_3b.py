"""GSTR-3B, which is compared with the other files and gives the reversals"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

OLD_KINDS = ("GSTR-2B", "Purchase register", "GSTR-1", "Sales register")


def upgrade() -> None:
    figures = postgresql.JSONB(astext_type=sa.Text())
    op.add_column("claim_files", sa.Column("figures", figures, server_default="{}", nullable=False))
    _allow((*OLD_KINDS, "GSTR-3B"))


def downgrade() -> None:
    op.execute("DELETE FROM claim_files WHERE kind = 'GSTR-3B'")
    _allow(OLD_KINDS)
    op.drop_column("claim_files", "figures")


def _allow(kinds: tuple[str, ...]) -> None:
    name, listed = op.f("ck_claim_files_filekind"), ", ".join(f"'{kind}'" for kind in kinds)
    op.drop_constraint(name, "claim_files", type_="check")
    op.create_check_constraint(name, "claim_files", f"kind IN ({listed})")
