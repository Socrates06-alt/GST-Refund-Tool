"""An error or note as the client reads it: a short name, and one plain line."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    name: str
    line: str
    field: str = ""
