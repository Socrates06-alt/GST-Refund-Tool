"""What several screens send or get back."""

from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    PlainSerializer,
    WithJsonSchema,
)

from app.core.dates import Month
from app.core.explain import explain
from app.core.finding import Finding
from app.core.problems import Unreadable
from app.storage.tables import Claim, ClaimStatus, Job, JobKind, JobStatus
from app.web.answers import Error


def _read_month(value: object) -> Month:
    if isinstance(value, Month):
        return value
    try:
        return Month.read(value)
    except Unreadable:
        raise ValueError("not a month") from None


# Written as 032025
MonthText = Annotated[
    Month,
    BeforeValidator(_read_month),
    PlainSerializer(lambda month: month.as_claim, return_type=str),
    WithJsonSchema({"type": "string", "example": "032025"}),
]


class Shape(BaseModel):
    """Filled straight from a saved record."""

    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True)


class Seen(BaseModel):
    """The version on the client's screen."""

    seen: int


class Months(BaseModel):
    first: MonthText | None = None
    last: MonthText | None = None


class ClaimShape(Shape):
    id: int
    version: int
    title: str
    first: MonthText | None
    last: MonthText | None
    status: ClaimStatus
    is_earlier: bool
    needs_filling: bool


def claim_shape(claim: Claim | None) -> ClaimShape | None:
    return claim and ClaimShape.model_validate(claim)


class JobShape(Shape):
    """Background work. Ask again until it's Done or Failed."""

    id: int
    kind: JobKind
    status: JobStatus
    step: str
    number: int
    of: int
    errors: list[Error]

    @classmethod
    def of_job(cls, job: Job) -> Self:
        return cls.model_validate(job)


def as_error(finding: Finding | None, value: str = "") -> Error | None:
    """`value` is what's in its cell, for an error in a sheet."""
    if finding is None:
        return None
    why = finding.why or explain(finding.name, value)
    return Error(name=finding.name, line=finding.line, field=finding.field, why=why)
