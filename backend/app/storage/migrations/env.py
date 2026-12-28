"""Run by Alembic, which brings the database up to date with app/storage/tables."""

from alembic import context

from app import config
from app.storage.database import open_database
from app.storage.tables import Base
from app.storage.tables.base import MonthColumn


def write_type(kind: str, column: object, _: object) -> str | bool:
    """A migration must keep working after the code changes, so it names only plain types."""
    return "sa.Date()" if kind == "type" and isinstance(column, MonthColumn) else False


url = context.config.attributes.get("url") or config.database_url()
with open_database(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, render_item=write_type)
    with context.begin_transaction():
        context.run_migrations()
