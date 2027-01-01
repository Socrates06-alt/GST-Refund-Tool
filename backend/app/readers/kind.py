"""Tells what a file is, so the client can add all of them in one place."""

from app.core.file_kind import REGISTERS, FileKind
from app.core.text import clean_text
from app.readers import gstr_2b, register
from app.readers.errors import unknown_file
from app.readers.excel import Sheets
from app.readers.table import SEARCH_ROWS, find_places

_SHEETS_OF_2B = {gstr_2b.B2B, gstr_2b.CDNR, gstr_2b.READ_ME, *gstr_2b.AMENDED}


def tell_kind(sheets: Sheets, place: FileKind | None = None) -> FileKind:
    """One with a sheet or column missing is still told, so the client sees what's missing.

    The two registers have the same columns. If neither the title nor the sheet's name tells
    them apart, the place it was uploaded in does.
    """
    if _SHEETS_OF_2B & sheets.keys():
        return FileKind.TWO_B
    needed = {field for field, h in register.HEADINGS.items() if not h.optional}
    table = find_places(sheets, register.HEADINGS)
    if len(table.places.keys() & needed) * 2 < len(needed):
        raise unknown_file()
    above = [cell for row in sheets[table.sheet][: min(table.start, SEARCH_ROWS)] for cell in row]
    for text in (*above, table.sheet):
        known = clean_text(text).replace(" ", "").lower()
        for kind in REGISTERS:
            if kind.replace(" ", "").lower() in known:
                return kind
    return place if place in REGISTERS else FileKind.REGISTER
