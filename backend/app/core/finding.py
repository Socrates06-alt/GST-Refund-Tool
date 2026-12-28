"""An error or note as the client reads it: a short name, and one plain line."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    name: str
    line: str
    field: str = ""


class Refused(Exception):
    """The action wasn't done, because of these errors."""

    def __init__(self, *findings: Finding) -> None:
        super().__init__("; ".join(f"{f.name}: {f.line}" for f in findings))
        self.findings = findings


def refuse_if(findings: list[Finding]) -> None:
    if findings:
        raise Refused(*findings)
