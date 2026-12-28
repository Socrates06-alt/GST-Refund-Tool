"""first tables"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Rows read from a file can be added and removed with their file, but never changed
AS_READ = ("two_b_documents", "register_items")


def upgrade() -> None:
    op.create_table(
        "clients",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column(
            "filing",
            sa.Enum(
                "Monthly",
                "Quarterly",
                name="filing",
                native_enum=False,
                create_constraint=True,
                length=40,
            ),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clients")),
        sa.UniqueConstraint("gstin", name=op.f("uq_clients_gstin")),
    )
    op.create_table(
        "claims",
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "Draft",
                "Exported",
                "Filed",
                name="claimstatus",
                native_enum=False,
                create_constraint=True,
                length=40,
            ),
            nullable=False,
        ),
        sa.Column("is_earlier", sa.Boolean(), nullable=False),
        sa.Column("final_2b_ticked", sa.Boolean(), nullable=False),
        sa.Column("register_ticked", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "NOT is_earlier OR status = 'Filed'", name=op.f("ck_claims_earlier_is_filed")
        ),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], name=op.f("fk_claims_client_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claims")),
        sa.UniqueConstraint("id", "client_id", name=op.f("uq_claims_id_client_id")),
    )
    op.create_index(op.f("ix_claims_client_id"), "claims", ["client_id"], unique=False)
    op.create_table(
        "master_entries",
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["client_id"], ["clients.id"], name=op.f("fk_master_entries_client_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_master_entries")),
    )
    op.create_index(
        op.f("ix_master_entries_client_id"), "master_entries", ["client_id"], unique=False
    )
    op.create_table(
        "blocked_credit_answers",
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("item", sa.Text(), nullable=False),
        sa.Column(
            "answer",
            sa.Enum(
                "No",
                "Yes",
                "Partially",
                name="blockedanswer",
                native_enum=False,
                create_constraint=True,
                length=40,
            ),
            nullable=False,
        ),
        sa.Column("first_found_in", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["client_id"], ["clients.id"], name=op.f("fk_blocked_credit_answers_client_id")
        ),
        sa.ForeignKeyConstraint(
            ["first_found_in"],
            ["claims.id"],
            name=op.f("fk_blocked_credit_answers_first_found_in"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_blocked_credit_answers")),
        sa.UniqueConstraint(
            "client_id", "hsn", name=op.f("uq_blocked_credit_answers_client_id_hsn")
        ),
    )
    op.create_index(
        op.f("ix_blocked_credit_answers_first_found_in"),
        "blocked_credit_answers",
        ["first_found_in"],
        unique=False,
    )
    op.create_table(
        "claim_files",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "GSTR-2B",
                "Purchase register",
                name="filekind",
                native_enum=False,
                create_constraint=True,
                length=40,
            ),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("stored_as", sa.Text(), nullable=False),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("error_name", sa.Text(), nullable=True),
        sa.Column("error_line", sa.Text(), nullable=True),
        sa.Column("unread", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("month", sa.Date(), nullable=True),
        sa.Column("gstin", sa.Text(), nullable=True),
        sa.Column("other_sheets", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("amendments", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("fingerprint", sa.Text(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["claim_id"], ["claims.id"], name=op.f("fk_claim_files_claim_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claim_files")),
        sa.UniqueConstraint("stored_as", name=op.f("uq_claim_files_stored_as")),
    )
    op.create_index(op.f("ix_claim_files_claim_id"), "claim_files", ["claim_id"], unique=False)
    op.create_table(
        "claim_months",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["claim_id", "client_id"],
            ["claims.id", "claims.client_id"],
            name=op.f("fk_claim_months_claim_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claim_months")),
        sa.UniqueConstraint("client_id", "month", name=op.f("uq_claim_months_client_id_month")),
    )
    op.create_index(op.f("ix_claim_months_claim_id"), "claim_months", ["claim_id"], unique=False)
    op.create_table(
        "register_items",
        sa.Column("party", sa.Text(), nullable=False),
        sa.Column("item", sa.Text(), nullable=False),
        sa.Column("group", sa.Text(), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("igst_rate", sa.Numeric(), nullable=True),
        sa.Column("cgst_rate", sa.Numeric(), nullable=True),
        sa.Column("sgst_rate", sa.Numeric(), nullable=True),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["claim_files.id"],
            name=op.f("fk_register_items_file_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_register_items")),
    )
    op.create_index(op.f("ix_register_items_file_id"), "register_items", ["file_id"], unique=False)
    op.create_table(
        "two_b_documents",
        sa.Column("sheet", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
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
        sa.Column("invoice_type", sa.Text(), nullable=False),
        sa.Column("reverse_charge", sa.Boolean(), nullable=True),
        sa.Column("cess", sa.Numeric(), nullable=True),
        sa.Column("itc_available", sa.Boolean(), nullable=True),
        sa.Column("declared_reduction", sa.Numeric(), nullable=True),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["claim_files.id"],
            name=op.f("fk_two_b_documents_file_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_two_b_documents")),
    )
    op.create_index(
        op.f("ix_two_b_documents_file_id"), "two_b_documents", ["file_id"], unique=False
    )
    op.create_table(
        "inward_invoices",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("supply_type", sa.Text(), nullable=False),
        sa.Column("gstin", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("document_type", sa.Text(), nullable=False),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("port_code", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("return_period", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("left_out", sa.Boolean(), nullable=False),
        sa.Column("match_removed", sa.Boolean(), nullable=False),
        sa.Column("entered_twice", sa.Boolean(), nullable=True),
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
            name=op.f("fk_inward_invoices_claim_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["two_b_documents.id"],
            name=op.f("fk_inward_invoices_document_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inward_invoices")),
        sa.UniqueConstraint("document_id", name=op.f("uq_inward_invoices_document_id")),
    )
    op.create_index(
        op.f("ix_inward_invoices_claim_id"), "inward_invoices", ["claim_id"], unique=False
    )
    op.create_table(
        "changes",
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("invoice_id", sa.Integer(), nullable=True),
        sa.Column("row_id", sa.Integer(), nullable=True),
        sa.Column("field", sa.Text(), nullable=False),
        sa.Column("old", sa.Text(), nullable=True),
        sa.Column("new", sa.Text(), nullable=True),
        sa.Column(
            "at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["claim_id"], ["claims.id"], name=op.f("fk_changes_claim_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["inward_invoices.id"],
            name=op.f("fk_changes_invoice_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_changes")),
    )
    op.create_index(op.f("ix_changes_claim_id"), "changes", ["claim_id"], unique=False)
    op.create_index(op.f("ix_changes_invoice_id"), "changes", ["invoice_id"], unique=False)
    op.create_table(
        "inward_rows",
        sa.Column("invoice_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("hsn", sa.Text(), nullable=False),
        sa.Column("rate", sa.Numeric(), nullable=True),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=True),
        sa.Column("igst", sa.Numeric(), nullable=True),
        sa.Column("cgst", sa.Numeric(), nullable=True),
        sa.Column("sgst", sa.Numeric(), nullable=True),
        sa.Column("cess", sa.Numeric(), nullable=True),
        sa.Column("total_tax", sa.Numeric(), nullable=True),
        sa.Column("blocked", sa.Text(), nullable=False),
        sa.Column("eligible", sa.Text(), nullable=False),
        sa.Column("eligible_itc", sa.Numeric(), nullable=True),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
            ["inward_invoices.id"],
            name=op.f("fk_inward_rows_invoice_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inward_rows")),
    )
    op.create_index(op.f("ix_inward_rows_invoice_id"), "inward_rows", ["invoice_id"], unique=False)

    op.execute("""
        CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'rows read from a file are never changed';
        END $$
    """)
    for table in AS_READ:
        op.execute(
            f"CREATE TRIGGER never_changed BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_inward_rows_invoice_id"), table_name="inward_rows")
    op.drop_table("inward_rows")
    op.drop_index(op.f("ix_changes_invoice_id"), table_name="changes")
    op.drop_index(op.f("ix_changes_claim_id"), table_name="changes")
    op.drop_table("changes")
    op.drop_index(op.f("ix_inward_invoices_claim_id"), table_name="inward_invoices")
    op.drop_table("inward_invoices")
    op.drop_index(op.f("ix_two_b_documents_file_id"), table_name="two_b_documents")
    op.drop_table("two_b_documents")
    op.drop_index(op.f("ix_register_items_file_id"), table_name="register_items")
    op.drop_table("register_items")
    op.drop_index(op.f("ix_claim_months_claim_id"), table_name="claim_months")
    op.drop_table("claim_months")
    op.drop_index(op.f("ix_claim_files_claim_id"), table_name="claim_files")
    op.drop_table("claim_files")
    op.drop_index(
        op.f("ix_blocked_credit_answers_first_found_in"), table_name="blocked_credit_answers"
    )
    op.drop_table("blocked_credit_answers")
    op.drop_index(op.f("ix_master_entries_client_id"), table_name="master_entries")
    op.drop_table("master_entries")
    op.drop_index(op.f("ix_claims_client_id"), table_name="claims")
    op.drop_table("claims")
    op.drop_table("clients")
    op.execute("DROP FUNCTION refuse_change")
