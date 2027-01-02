# Statement 1A: Inward (B2B and B2B-CDNR)

What each 1A inward column needs, from A to U.

- When each column is filled, and every error by screen: [tool_order.md](tool_order.md)
- What must be ready before starting: [setup_rules.md](setup_rules.md)
- HSNs to ask about under 17(5): [17(5)_list.md](17%285%29_list.md)
- GST rates by date: [GST_list.md](GST_list.md)

The tool uses these rules twice: first to fill the rows, then to check them. Anything it finds appears in the review.

Every error stops the export until it's corrected. A grey note is only information: a close match, a repeat removed from the register's entries, 2B's rate used when the register shows different rates, or a change from 2B.

Every cell can be edited and rows can be added, as in [Editing and adding rows](tool_order.md#editing-and-adding-rows).

## 1. Main table

| Col | 1A field | From 2B | How the tool fills it | Errors |
|---|---|---|---|---|
| A | Sr. No. | Not in 2B | Numbers the rows 1, 2, 3… | – |
| B | Type of Inward Supply | Supply Attract Reverse Charge | No or N → Inward Supplies from Registered Persons. Yes or Y → Inward Supplies liable to Reverse Charge (Registered Persons) | Blank, or not Yes/No (or Y/N) |
| C | GSTIN of Supplier / Self GSTIN | GSTIN of supplier | Copied, in capitals | Blank, wrong format, mistyped (check digit doesn't match), or the client's own GSTIN |
| D | Name of Supplier | Trade/Legal name | Copied, without `"` and `/` | Blank, or over 100 characters |
| E | Type of Document | B2B: the sheet itself. B2B-CDNR: Note type | B2B → Invoice/Bill of Entry. B2B-CDNR → Credit Note or Debit Note | Note type is blank or something else |
| F | No./B/E No. | Invoice number / Note number | Copied | Blank, made only of 0, `/` and `-`, over 16 characters, or has anything except letters, digits, `/` and `-` |
| G | Port Code | Not needed | Blank. The client can type it | – |
| H | Date | Invoice Date / Note date | Written as dd-mm-yyyy | Blank, invalid, before 01-07-2017, in the future, or after the To month. Before the From month is allowed |
| I | HSN/SAC | **Not in 2B** | Register, for each item. If it's not there, or isn't 4, 6 or 8 digits (such as "BOX"), from the master when the supplier has only one HSN. Otherwise blank | Blank, or not 4, 6 or 8 digits |
| J | Tax Rate | **Not in 2B** | Register: IGST %, or CGST % + SGST % when equal. If the value agrees but the tax differs from 2B, 2B's rate. If the register has no rate, calculated as tax ÷ taxable value, without cess. Written as `18`, not `18%` | Blank, not a valid number, CGST % and SGST % differ in the register (left blank), or not in the [GST list](GST_list.md) for that date and not typed by the client (mixed or odd), or a special rate that doesn't fit the HSN |
| K | Category of Inward Supplies | **Not in 2B** | SAC 99 → Input Services. Otherwise from the master (Supplier GSTIN + HSN). If not there, or if the register's Stock Group is Fixed Asset but the master says Inputs, blank. Never guessed for goods | Blank, SAC 99 with another category, or goods marked Input Services |
| L | Taxable Value | Taxable Value | One row: copied from 2B. Split rows: register Amount, for each row | Blank, invalid, or less than the GST amount |
| M | Integrated Tax | Integrated Tax | One row: copied from 2B. Split rows: from the register. Blank if CGST + SGST applies | Filled along with Central or State/UT Tax, or all three are blank. Doesn't match value × rate |
| N | Central Tax | Central Tax | Same as Integrated Tax. Blank if IGST applies | Filled without State/UT Tax, or differs from it by more than ₹1. Doesn't match value × rate |
| O | State/UT Tax | State/UT Tax | Same as Integrated Tax. Blank if IGST applies | Filled without Central Tax, or differs from it by more than ₹1. Doesn't match value × rate |
| P | Cess | Cess | Copied from 2B. If the invoice is split, the client types it on that item's row | Invoice is split and has cess, but it isn't on any row |
| Q | Total Tax Paid | Taxes that apply | Adds up IGST, or CGST + SGST, plus cess if any | Typed by the client, and isn't that total |
| R | ITC Not Available u/s 17(5) | **Not in 2B** | HSN has a saved answer for this client → that answer. HSN is on the [built-in list](17%285%29_list.md) → blank, to ask. Otherwise → No | Not answered |
| S | Eligible for ITC | ITC Availability | 2B says No → No. Otherwise from 17(5): No → Yes, Yes → No, Partially → Partially | Blank, doesn't agree with 17(5), or 2B's ITC Availability is blank or unclear |
| T | Amount of Eligible ITC | **Not in 2B** | Yes → Total Tax Paid. No → 0. Partially → client types it for each row | Blank, not a number, more than Total Tax Paid, or more than 0 when Eligible for ITC is No |
| U | GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet), or the file name if there's no such sheet | Written as mm-yyyy | Blank, or wrong format |

**For every amount:** the tool removes commas, rounds to 2 decimals and makes credit notes positive. A minus amount on an invoice or debit note, or more than 15 digits, must be fixed.

**Small differences:** up to ₹1 is ignored when amounts are compared, except in three checks that the utility does to the paisa: Total Tax Paid equals the taxes added up, Amount of Eligible ITC isn't more than Total Tax Paid, and tax isn't more than Taxable Value. Taxes that don't apply stay blank, not 0.

**Eligible for ITC:** if 2B says No, it's No and the amount is 0, whatever the 17(5) answer. That isn't a disagreement.

**Credit note where ITC isn't to be reduced:** if 2B says No under "Whether ITC to be reduced" and 17(5) is No, Eligible for ITC is No and Amount of Eligible ITC is 0, as nothing is to be taken back.

**Credit note with a smaller ITC reduction:** 2B can show that the client declared less ITC to be reduced than the note's full tax. Then, if 17(5) is No, Eligible for ITC is Partially and Amount of Eligible ITC is the declared amount. The tax columns stay as in 2B. This isn't a disagreement with 17(5), and it's listed in the export summary. If 2B shows "NA" or the full tax, the note is filled as usual.

**New entries:** when the client types a new HSN or category, or answers 17(5), the row is rechecked. If it passes, the supplier + HSN and category are added to the master, and the 17(5) answer to the client's 17(5) list.

**Changing one row:** Category and 17(5) can be changed on a single row without changing the master or the 17(5) list. Two items with the same HSN but different categories stay as separate rows.

## 2. Rules across rows

| Rule | What it means | Result |
|---|---|---|
| Same document | Rows with the same GSTIN, document type, document number and financial year are one document. | Tool groups them |
| In the register | Each 2B invoice is looked up in the register. If it isn't found, the tool fills what it can from 2B and the master, and the client types only the blank cells in the sheet itself. The client types them from the bill. | Error on the blank cells |
| Items add up to 2B | The items' taxable value and taxes must equal 2B, within ₹1. Small rounding differences go to the largest row. If only the tax differs and 2B's tax works out to a rate in the GST list, the tool uses 2B's rate for every item. If the register is [2, 3 or more times 2B](tool_order.md#4-compare-the-totals), the invoice may be entered more than once: an exact repeat is used once, and otherwise the client is asked. | Error, if the tool can't settle it |
| One row per HSN, rate and category | Items of one document with the same HSN/SAC, tax rate and category go into one row, even after an edit. | Tool merges them |
| No duplicate rows | One document can't repeat the same HSN/SAC, tax rate and category. Checked for safety after merging. | Error |
| Same invoice twice | The same document can't come in twice, even in two months or after an edit. It isn't merged, as that would double the ITC. The client leaves out one, or corrects the number or GSTIN. It also can't be in another claim of the same client, unless it was left out there. Claims entered only by month can't be checked. | Error |
| Edited or added amounts | The invoice must still equal 2B, within ₹1, unless 2B's own amounts had an error and were corrected, or the client [confirms that 2B is wrong](tool_order.md#when-2b-is-wrong). Even then it can't claim more than 2B. | Error |
| Only invoices in 2B | Rows can be added only to an invoice in 2B. Nothing outside 2B goes into 1A. | Error |
| No shared note numbers | A credit note and a debit note from the same GSTIN can't have the same number in one financial year. | Error |
| Details must match | All rows of one document have the same supply type, supplier name, date and 2B period. | Tool keeps them once for each document |
| Row limit | Up to 9,991 rows in one file. Above that, the export is split into several files, keeping each invoice in one file. | Tool splits them |
| Totals | Invoices and debit notes are added. Credit notes are subtracted. | Tool calculates |
