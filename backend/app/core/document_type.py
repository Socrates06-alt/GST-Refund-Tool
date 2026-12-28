from enum import StrEnum


class DocumentType(StrEnum):
    INVOICE = "Invoice/Bill of Entry"
    CREDIT_NOTE = "Credit Note"
    DEBIT_NOTE = "Debit Note"
