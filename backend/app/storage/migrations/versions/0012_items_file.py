"""An item can be in the outward master with several HSNs, until the client keeps one"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

OLD, NEW = "uq_item_hsns_client_id_key", "uq_item_hsns_client_id_key_hsn"


def upgrade() -> None:
    op.drop_constraint(op.f(OLD), "item_hsns", type_="unique")
    op.create_unique_constraint(op.f(NEW), "item_hsns", ["client_id", "key", "hsn"])


def downgrade() -> None:
    op.execute(
        "DELETE FROM item_hsns a USING item_hsns b "
        "WHERE a.client_id = b.client_id AND a.key = b.key AND a.id > b.id"
    )
    op.drop_constraint(op.f(NEW), "item_hsns", type_="unique")
    op.create_unique_constraint(op.f(OLD), "item_hsns", ["client_id", "key"])
