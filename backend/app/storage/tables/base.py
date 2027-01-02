"""What all tables share."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, DateTime, Enum, MetaData, Numeric, Text, TypeDecorator, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

from app.core.dates import Month


class MonthColumn(TypeDecorator[Month]):
    """A month, saved as its first day."""

    impl = Date
    cache_ok = True

    def process_bind_param(self, value: Month | None, dialect: object) -> date | None:
        return value.first_day if value else None

    def process_result_value(self, value: date | None, dialect: object) -> Month | None:
        return Month.of(value) if value else None


def choice(kind: type[StrEnum], name: str = "") -> Enum:
    """A column that takes only the values of a list, saved as the client reads them.

    The name is needed for a second column of the same list in a table.
    """
    return Enum(
        kind,
        native_enum=False,
        create_constraint=True,
        length=40,
        name=name or kind.__name__.lower(),
        values_callable=lambda options: [option.value for option in options],
    )


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    # Numeric without a size keeps every digit, so an odd amount in a file is saved, not refused
    type_annotation_map = {  # noqa: RUF012
        str: Text,
        Decimal: Numeric,
        Month: MonthColumn,
        datetime: DateTime(timezone=True),
        dict: JSONB,
        list: JSONB,
    }

    id: Mapped[int] = mapped_column(primary_key=True)


class Editable:
    """A record people can change.

    The version goes up at each change, so one person's change can't overwrite another's.
    """

    version: Mapped[int]
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    @declared_attr.directive
    def __mapper_args__(cls) -> dict:
        return {"version_id_col": cls.version}
