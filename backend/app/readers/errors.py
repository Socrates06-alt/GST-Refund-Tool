"""Why a file can't be used. The names and lines are the ones in tool_order.md."""

from collections.abc import Sequence

from app.core.finding import Finding

FROM_PORTAL = "Upload the 2B as downloaded from the portal"
GSTR_1_FROM_PORTAL = "Upload the GSTR-1 as downloaded from the portal"
GSTR_3B_FROM_PORTAL = "Upload the GSTR-3B PDF as downloaded from the portal"


class FileError(Exception):
    def __init__(self, name: str, line: str) -> None:
        super().__init__(f"{name}: {line}")
        self.finding = Finding(name, line)


def cannot_read() -> FileError:
    return FileError("Can't read", "Upload an Excel file without a password")


def unknown_file() -> FileError:
    return FileError("Wrong file", "Upload the 2B or a register")


def sheet_missing(sheet: str) -> FileError:
    return FileError("Sheet missing", f"Upload the full file. This one has no {sheet} sheet")


def columns_missing(columns: Sequence[str]) -> FileError:
    *others, last = columns
    names = f"{', '.join(others)} and {last}" if others else last
    return FileError("Columns missing", f"The file needs {names}")


def no_rows(what: str) -> FileError:
    return FileError("No rows in this file", f"Fill in its {what}, then upload it again")


def month_unknown() -> FileError:
    return FileError("Month unclear", FROM_PORTAL)


def gstin_unknown() -> FileError:
    return FileError("GSTIN unclear", FROM_PORTAL)


def cannot_read_gstr_1() -> FileError:
    return FileError("Can't read", GSTR_1_FROM_PORTAL)


def not_a_gstr_1() -> FileError:
    return FileError("Wrong file", GSTR_1_FROM_PORTAL)


def not_filed() -> FileError:
    return FileError("Not filed", "File this GSTR-1 on the portal, then upload it again")


def cannot_read_gstr_3b() -> FileError:
    return FileError("Can't read", GSTR_3B_FROM_PORTAL)


def not_a_gstr_3b() -> FileError:
    return FileError("Wrong file", GSTR_3B_FROM_PORTAL)


def not_a_monthly_3b() -> FileError:
    return FileError("Not monthly", "Upload the 3B of one month")


def gstr_3b_not_filed() -> FileError:
    return FileError("Not filed", "File this 3B on the portal, then upload it again")
