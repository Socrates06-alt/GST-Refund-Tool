"""Why a file can't be used. The names and lines are the ones in tool_order.md."""

from collections.abc import Sequence

from app.core.finding import Finding

FROM_PORTAL = "Upload the 2B as downloaded from the portal"


class FileError(Exception):
    def __init__(self, name: str, line: str) -> None:
        super().__init__(f"{name}: {line}")
        self.finding = Finding(name, line)


def cannot_read() -> FileError:
    return FileError("Can't read the file", "Upload an Excel file that isn't locked")


def unknown_file() -> FileError:
    return FileError("Not a 2B or a register", "Upload the 2B or the purchase register")


def sheet_missing(sheet: str) -> FileError:
    return FileError("Sheet missing", f"{sheet} sheet is missing. Upload the full file")


def columns_missing(columns: Sequence[str]) -> FileError:
    *others, last = columns
    names = f"{', '.join(others)} and {last}" if others else last
    return FileError("Columns missing", f"{names} {'are' if others else 'is'} missing")


def month_unknown() -> FileError:
    return FileError("Can't tell the month", FROM_PORTAL)


def gstin_unknown() -> FileError:
    return FileError("Can't tell the GSTIN", FROM_PORTAL)
