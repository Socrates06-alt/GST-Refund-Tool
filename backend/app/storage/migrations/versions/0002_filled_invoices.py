"""filled invoices"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "claims",
        sa.Column("needs_filling", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "inward_invoices",
        sa.Column("identity", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )
    op.add_column("inward_invoices", sa.Column("position", sa.Integer(), nullable=False))
    op.add_column("inward_invoices", sa.Column("match", sa.Text(), nullable=True))
    op.add_column("inward_invoices", sa.Column("register_number", sa.Text(), nullable=False))
    op.add_column("inward_invoices", sa.Column("totals", sa.Text(), nullable=True))
    op.add_column(
        "inward_invoices",
        sa.Column("old_rates", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )
    op.alter_column("inward_invoices", "document_id", existing_type=sa.INTEGER(), nullable=True)
    op.create_unique_constraint(
        op.f("uq_inward_invoices_claim_id_identity"), "inward_invoices", ["claim_id", "identity"]
    )
    op.drop_constraint(
        op.f("fk_inward_invoices_document_id"), "inward_invoices", type_="foreignkey"
    )
    op.create_foreign_key(
        op.f("fk_inward_invoices_document_id"),
        "inward_invoices",
        "two_b_documents",
        ["document_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "inward_rows", sa.Column("items", postgresql.JSONB(astext_type=sa.Text()), nullable=False)
    )
    op.add_column("two_b_documents", sa.Column("itc_to_be_reduced", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("two_b_documents", "itc_to_be_reduced")
    op.drop_column("inward_rows", "items")
    op.drop_constraint(
        op.f("fk_inward_invoices_document_id"), "inward_invoices", type_="foreignkey"
    )
    op.create_foreign_key(
        op.f("fk_inward_invoices_document_id"),
        "inward_invoices",
        "two_b_documents",
        ["document_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        op.f("uq_inward_invoices_claim_id_identity"), "inward_invoices", type_="unique"
    )
    op.alter_column("inward_invoices", "document_id", existing_type=sa.INTEGER(), nullable=False)
    op.drop_column("inward_invoices", "old_rates")
    op.drop_column("inward_invoices", "totals")
    op.drop_column("inward_invoices", "register_number")
    op.drop_column("inward_invoices", "match")
    op.drop_column("inward_invoices", "position")
    op.drop_column("inward_invoices", "identity")
    op.drop_column("claims", "needs_filling")
