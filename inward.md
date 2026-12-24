# Statement 1A: Inward (B2B and B2B-CDNR)

## 1. Main table

| Col | 1A field | From 2B | How the tool fills it | Error (stops export) | Warning |
|---|---|---|---|---|---|
| A | Sr. No. | Not in 2B | Numbers the rows 1, 2, 3… | – | – |
| B | Type of Inward Supply | Supply Attract Reverse Charge | N → Inward Supplies from Registered Persons. Y → Inward Supplies liable to Reverse Charge (Registered Persons) | Blank, or not Y/N | – |
| C | GSTIN of Supplier / Self GSTIN | GSTIN of supplier | Copied | Blank, wrong format, or your own GSTIN | Looks mistyped (check digit doesn't match) |
| D | Name of Supplier | Trade/Legal name | Copied, without `"` and `/` | Blank, or over 100 characters | – |
| E | Type of Document | B2B: the sheet itself. B2B-CDNR: Note type | B2B → Invoice/Bill of Entry. B2B-CDNR → Credit Note or Debit Note | Note type is blank or something else | – |
| F | No./B/E No. | Invoice number / Note number | Copied | Blank, just 0, over 16 characters, or has anything except letters, digits, `/` and `-` | – |
| G | Port Code | Not needed | Always blank | – | – |
| H | Date | Invoice Date / Note date | Written as dd-mm-yyyy | Blank, invalid, before 01-07-2017, in the future, or after the To period | Before the From period |
| I | HSN/SAC | **Not in 2B** | Another source, or you | Blank, or not 4, 6 or 8 digits | – |
| J | Tax Rate | **Not in 2B** | Another source, or suggested for you to confirm. Written as `18`, not `18%` | Blank, or not a valid number | Unusual tax rate |
| K | Category of Inward Supplies | **Not in 2B** | Another source, or you | Blank | – |
| L | Taxable Value | Taxable Value | Copied | Blank, or less than the GST amount | – |
| M | Integrated Tax | Integrated Tax | Copied. Blank if CGST + SGST applies | Filled along with Central or State/UT Tax, or all three are blank | Doesn't match value × rate |
| N | Central Tax | Central Tax | Copied. Blank if IGST applies | Filled without State/UT Tax | Doesn't match value × rate, or differs from State/UT Tax |
| O | State/UT Tax | State/UT Tax | Copied. Blank if IGST applies | Filled without Central Tax | Doesn't match value × rate, or differs from Central Tax |
| P | Cess | Cess | Copied | – | – |
| Q | Total Tax Paid | All four taxes | Adds them up | – | – |
| R | ITC Not Available u/s 17(5) | **Not in 2B** | You pick Yes, No or Partially | Blank | Yes here, but Eligible for ITC is also Yes |
| S | Eligible for ITC | ITC Availability | No → suggests No. Yes → you confirm | Blank | Same as 17(5) above |
| T | Amount of Eligible ITC | **Not in 2B** | Yes → suggests Total Tax Paid. Partially → you enter it. No → 0 | Blank, or more than Total Tax Paid | – |
| U | GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet) | Written as mm-yyyy | Blank, or wrong format | – |

**For every amount:** the tool removes commas, rounds to 2 decimals and makes credit notes positive. A minus amount on an invoice or debit note is an error.

## 2. Rules across rows

| Rule | What it means | Result |
|---|---|---|
| Same document | Rows with the same GSTIN, document type, document number and financial year are one document. | Tool groups them |
| Details must match | All rows of one document need the same supply type, supplier name, date and 2B period. | Error |
| No duplicate rows | One document can't repeat the same HSN/SAC, tax rate and category. | Error |
| No shared note numbers | A credit note and a debit note from the same GSTIN can't have the same number in one financial year. | Error |
| Totals | Invoices and debit notes are added. Credit notes are subtracted. | Tool calculates |
