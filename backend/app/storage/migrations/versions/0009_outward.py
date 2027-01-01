"""the outward side: GSTR-1, its rows in 1A, and the client's items"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

AS_READ = ("gstr1_documents", "gstr1_lines", "gstr1_small")
OLD_KINDS = ("GSTR-2B", "Purchase register")
KINDS = (*OLD_KINDS, "GSTR-1", "Sales register")


def upgrade() -> None:
    op.create_table(
        "item_hsns",
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("item", sa.Text(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("first_found_in", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], name=op.f("fk_item_hsns_client_id")),
        sa.ForeignKeyConstraint(
            ["first_found_in"],
            ["claims.id"],
            name=op.f("fk_item_hsns_first_found_in"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_hsns")),
        sa.UniqueConstraint("client_id", "key", name=op.f("uq_item_hsns_client_id_key")),
    )
    op.create_index(
        op.f("ix_item_hsns_first_found_in"), "item_hsns", ["first_found_in"], unique=False
    )
    op.create_table(
        "gstr1_documents",
        sa.Column("section", sa.Text(), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "Invoice/Bill of Entry",
                "Credit Note",
                "Debit Note",
                name="documenttype",
                native_enum=False,
                create_constraint=True,
                length=40,
            ),
            nullable=True,
        ),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["claim_files.id"],
            name=op.f("fk_gstr1_documents_file_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gstr1_documents")),
    )
    op.create_index(
        op.f("ix_gstr1_documents_file_id"), "gstr1_documents", ["file_id"], unique=False
    )
    op.create_table(
        "gstr1_small",
        sa.Column("place", sa.Text(), nullable=False),
        sa.Column("rate", sa.Numeric(), nullable=True),
        sa.Column("cess", sa.Numeric(), nullable=True),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["file_id"], ["claim_files.id"], name=op.f("fk_gstr1_small_file_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gstr1_small")),
    )
    op.create_index(op.f("ix_gstr1_small_file_id"), "gstr1_small", ["file_id"], unique=False)
    op.create_table(
        "gstr1_lines",
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("rate", sa.Numeric(), nullable=True),
        sa.Column("cess", sa.Numeric(), nullable=True),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["gstr1_documents.id"],
            name=op.f("fk_gstr1_lines_document_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gstr1_lines")),
    )
    op.create_index(
        op.f("ix_gstr1_lines_document_id"), "gstr1_lines", ["document_id"], unique=False
    )
    op.create_table(
        "outward_invoices",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=True),
        sa.Column("identity", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("supply_type", sa.Text(), nullable=False),
        sa.Column("document_type", sa.Text(), nullable=False),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unreadable", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("match", sa.Text(), nullable=True),
        sa.Column("register_number", sa.Text(), nullable=False),
        sa.Column("register_gstin", sa.Text(), nullable=False),
        sa.Column("register_value", sa.Numeric(), nullable=True),
        sa.Column("register_tax", sa.Numeric(), nullable=True),
        sa.Column("totals", sa.Text(), nullable=True),
        sa.Column("old_rates", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("left_out", sa.Boolean(), nullable=False),
        sa.Column("match_removed", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["claim_id"],
            ["claims.id"],
            name=op.f("fk_outward_invoices_claim_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["gstr1_documents.id"],
            name=op.f("fk_outward_invoices_document_id"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outward_invoices")),
        sa.UniqueConstraint(
            "claim_id", "identity", name=op.f("uq_outward_invoices_claim_id_identity")
        ),
        sa.UniqueConstraint("document_id", name=op.f("uq_outward_invoices_document_id")),
    )
    op.create_index(
        op.f("ix_outward_invoices_claim_id"), "outward_invoices", ["claim_id"], unique=False
    )
    op.create_index(
        "ix_outward_invoices_number",
        "outward_invoices",
        [sa.literal_column("upper(number)")],
        unique=False,
    )
    op.create_table(
        "outward_rows",
        sa.Column("invoice_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("added", sa.Boolean(), nullable=False),
        sa.Column("left_out", sa.Boolean(), nullable=False),
        sa.Column("items", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("groups", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("hsn_options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("rate", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("cess", sa.Numeric(), nullable=True),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unreadable", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "errors", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False
        ),
        sa.Column(
            "notes", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["outward_invoices.id"],
            name=op.f("fk_outward_rows_invoice_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outward_rows")),
    )
    op.create_index(
        op.f("ix_outward_rows_invoice_id"), "outward_rows", ["invoice_id"], unique=False
    )
    side = sa.Enum(
        "Inward", "Outward", name="sidename", native_enum=False, create_constraint=True, length=40
    )
    # Every change so far was on the inward side
    op.add_column("changes", sa.Column("side", side, server_default="Inward", nullable=False))
    op.alter_column("changes", "side", server_default=None)
    op.add_column(
        "claim_files",
        sa.Column(
            "other_tables",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    for table in AS_READ:
        op.execute(
            f"CREATE TRIGGER never_changed BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )
    _allow(KINDS)
    # A draft needs its GSTR-1s now. What the client corrected on the inward side stays
    op.execute("UPDATE claims SET needs_filling = true WHERE status = 'Draft'")


def _allow(kinds: tuple[str, ...]) -> None:
    name, listed = op.f("ck_claim_files_filekind"), ", ".join(f"'{kind}'" for kind in kinds)
    op.drop_constraint(name, "claim_files", type_="check")
    op.create_check_constraint(name, "claim_files", f"kind IN ({listed})")


def downgrade() -> None:
    op.execute("DELETE FROM changes WHERE side = 'Outward'")
    op.execute("DELETE FROM claim_files WHERE kind IN ('GSTR-1', 'Sales register')")
    _allow(OLD_KINDS)
    op.drop_column("claim_files", "other_tables")
    op.drop_column("changes", "side")
    op.drop_index(op.f("ix_outward_rows_invoice_id"), table_name="outward_rows")
    op.drop_table("outward_rows")
    op.drop_index("ix_outward_invoices_number", table_name="outward_invoices")
    op.drop_index(op.f("ix_outward_invoices_claim_id"), table_name="outward_invoices")
    op.drop_table("outward_invoices")
    op.drop_index(op.f("ix_gstr1_lines_document_id"), table_name="gstr1_lines")
    op.drop_table("gstr1_lines")
    op.drop_index(op.f("ix_gstr1_small_file_id"), table_name="gstr1_small")
    op.drop_table("gstr1_small")
    op.drop_index(op.f("ix_gstr1_documents_file_id"), table_name="gstr1_documents")
    op.drop_table("gstr1_documents")
    op.drop_index(op.f("ix_item_hsns_first_found_in"), table_name="item_hsns")
    op.drop_table("item_hsns")
