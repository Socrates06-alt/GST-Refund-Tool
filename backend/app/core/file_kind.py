from enum import StrEnum


class FileKind(StrEnum):
    TWO_B = "GSTR-2B"
    REGISTER = "Purchase register"
    GSTR_1 = "GSTR-1"
    SALES = "Sales register"
    GSTR_3B = "GSTR-3B"


REGISTERS = (FileKind.REGISTER, FileKind.SALES)
