# Statement 1A: Inward (B2B and B2B-CDNR)

What each 1A inward column needs, from A to U.

- When each column is filled: [tool_order.md](tool_order.md)
- What must be ready before starting: [setup_rules.md](setup_rules.md)

**Error** = stops the export. **Warning** = client only needs to look.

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
| I | HSN/SAC | **Not in 2B** | Register, for each item. If not there, from the master (client confirms or picks). Otherwise client enters it | Blank, or not 4, 6 or 8 digits | – |
| J | Tax Rate | **Not in 2B** | Register: IGST %, or CGST % + SGST % when equal. Otherwise calculated as tax ÷ taxable value: a normal slab is prefilled, any other rate is confirmed by the client. Written as `18`, not `18%` | Blank, or not a valid number | Unusual tax rate, or CGST % and SGST % differ in the register |
| K | Category of Inward Supplies | **Not in 2B** | SAC 99 → Input Services. Otherwise from the master (Supplier GSTIN + HSN). If not there, client enters it and it's saved to the master | Blank, SAC 99 with another category, or goods marked Input Services | – |
| L | Taxable Value | Taxable Value | One row: copied from 2B. Split rows: register Amount, for each row; the total must equal 2B | Blank, less than the GST amount, or total differs from 2B | – |
| M | Integrated Tax | Integrated Tax | One row: copied from 2B. Split rows: from the register; the total must equal 2B. Blank if CGST + SGST applies | Filled along with Central or State/UT Tax, all three are blank, or total differs from 2B | Doesn't match value × rate |
| N | Central Tax | Central Tax | Same as Integrated Tax. Blank if IGST applies | Filled without State/UT Tax, or total differs from 2B | Doesn't match value × rate, or differs from State/UT Tax |
| O | State/UT Tax | State/UT Tax | Same as Integrated Tax. Blank if IGST applies | Filled without Central Tax, or total differs from 2B | Doesn't match value × rate, or differs from Central Tax |
| P | Cess | Cess | Copied from 2B. If the invoice is split, client says which row it belongs to | – | – |
| Q | Total Tax Paid | Taxes that apply | Adds up IGST, or CGST + SGST, plus cess if any | – | – |
| R | ITC Not Available u/s 17(5) | **Not in 2B** | Client picks No, Yes or Partially | Blank | Doesn't agree with Eligible for ITC |
| S | Eligible for ITC | ITC Availability | 2B says No → No. Otherwise from 17(5): No → Yes, Yes → No, Partially → Partially | Blank | Doesn't agree with 17(5) |
| T | Amount of Eligible ITC | **Not in 2B** | Yes → Total Tax Paid. No → 0. Partially → client enters the allowed part | Blank, or more than Total Tax Paid | – |
| U | GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet) | Written as mm-yyyy | Blank, or wrong format | – |

**For every amount:** the tool removes commas, rounds to 2 decimals and makes credit notes positive. A minus amount on an invoice or debit note, or more than 15 digits, is an error.

## 2. Rules across rows

| Rule | What it means | Result |
|---|---|---|
| Same document | Rows with the same GSTIN, document type, document number and financial year are one document. | Tool groups them |
| Details must match | All rows of one document need the same supply type, supplier name, date and 2B period. | Error |
| One row per HSN, rate and category | Items of one document with the same HSN/SAC, tax rate and category go into one row. | Tool merges them |
| No duplicate rows | One document can't repeat the same HSN/SAC, tax rate and category. | Error |
| No shared note numbers | A credit note and a debit note from the same GSTIN can't have the same number in one financial year. | Error |
| Row limit | Up to 9,991 rows in one file. | Error |
| Totals | Invoices and debit notes are added. Credit notes are subtracted. | Tool calculates |
