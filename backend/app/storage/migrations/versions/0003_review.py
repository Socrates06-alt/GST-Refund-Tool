"""review"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

JSONB = postgresql.JSONB(astext_type=sa.Text())


# Name, kind, value for the rows already there, and whether it stays the default
INVOICE = (("unreadable", JSONB, "{}", False),)
ROW = (
    ("added", sa.Boolean(), "false", False),
    ("fixed_asset", sa.Boolean(), "false", False),
    ("unreadable", JSONB, "{}", False),
    ("errors", JSONB, "[]", True),
    ("notes", JSONB, "[]", True),
)


def _add(table: str, columns: tuple) -> None:
    for name, kind, value, keep in columns:
        op.add_column(table, sa.Column(name, kind, server_default=value, nullable=False))
        if not keep:
            op.alter_column(table, name, server_default=None)


def upgrade() -> None:
    _add("inward_invoices", INVOICE)
    _add("inward_rows", ROW)
    op.add_column("inward_invoices", sa.Column("register_value", sa.Numeric(), nullable=True))
    op.add_column("inward_invoices", sa.Column("register_tax", sa.Numeric(), nullable=True))
    op.execute("UPDATE inward_invoices SET entered_twice = false WHERE entered_twice IS NULL")
    op.alter_column("inward_invoices", "entered_twice", new_column_name="use_2b", nullable=False)
    op.create_index(
        "ix_inward_invoices_gstin_number", "inward_invoices", ["gstin", sa.text("upper(number)")]
    )
    # Nothing was saved in this table before
    op.drop_index("ix_changes_invoice_id", table_name="changes")
    for name in ("invoice_id", "row_id", "field", "old", "new"):
        op.drop_column("changes", name)
    for name in ("before", "added", "answers"):
        op.add_column("changes", sa.Column(name, JSONB, nullable=False))


def downgrade() -> None:
    for name in ("answers", "added", "before"):
        op.drop_column("changes", name)
    op.add_column("changes", sa.Column("new", sa.Text(), nullable=True))
    op.add_column("changes", sa.Column("old", sa.Text(), nullable=True))
    op.add_column("changes", sa.Column("field", sa.Text(), nullable=False))
    op.add_column("changes", sa.Column("row_id", sa.Integer(), nullable=True))
    op.add_column("changes", sa.Column("invoice_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_changes_invoice_id"),
        "changes",
        "inward_invoices",
        ["invoice_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_changes_invoice_id", "changes", ["invoice_id"])
    op.drop_index("ix_inward_invoices_gstin_number", table_name="inward_invoices")
    op.alter_column("inward_invoices", "use_2b", new_column_name="entered_twice", nullable=True)
    op.drop_column("inward_invoices", "register_tax")
    op.drop_column("inward_invoices", "register_value")
    for table, columns in (("inward_rows", ROW), ("inward_invoices", INVOICE)):
        for name, *_ in columns:
            op.drop_column(table, name)
