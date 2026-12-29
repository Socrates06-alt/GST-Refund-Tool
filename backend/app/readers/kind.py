"""Tells a 2B from a purchase register, so the client can add both in one place."""

from app.core.file_kind import FileKind
from app.readers import gstr_2b, register
from app.readers.errors import unknown_file
from app.readers.excel import Sheets
from app.readers.table import find_places

_SHEETS_OF_2B = {gstr_2b.B2B, gstr_2b.CDNR, gstr_2b.READ_ME, *gstr_2b.AMENDED}


def tell_kind(sheets: Sheets) -> FileKind:
    """One with a sheet or column missing is still told, so the client sees what's missing."""
    if _SHEETS_OF_2B & sheets.keys():
        return FileKind.TWO_B
    needed = {field for field, h in register.HEADINGS.items() if not h.optional}
    found = find_places(sheets, register.HEADINGS).places.keys() & needed
    if len(found) * 2 >= len(needed):
        return FileKind.REGISTER
    raise unknown_file()
