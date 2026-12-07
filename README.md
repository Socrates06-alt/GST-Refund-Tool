# GST refund tool - Statement 1A

**Offline utility v3.0 (from 1 Dec 2026)** - package `gstrefund/`, web page `app.py` at `/`.

Code layout (one file per stage):

    gstrefund/sources/gstr2b.py   read GSTR-2B (Excel or JSON)
    gstrefund/sources/gstr1.py    read GSTR-1
    gstrefund/sources/tally.py    read Tally HSN-wise purchase / sales registers into standard fields
    gstrefund/sources/detect.py   tell the uploaded files apart
    gstrefund/inward.py           2B bill -> match purchase register -> cross-check -> split -> fill (A-U)
    gstrefund/outward.py          GSTR-1 document -> sales register HSN -> rows (V-AF)
    gstrefund/rules.py            category, 17(5) hints, eligibility, per-client memory
    gstrefund/review.py           items not entered, held for the CA
    gstrefund/decisions.py        CA cards: Enter / Leave out / Edit, rows for each 2B sheet and parties without GSTIN
    gstrefund/checks.py           the utility's own validation rules
    gstrefund/export.py           portal JSON and review Excel
    gstrefund/pipeline.py         the whole run; re-check of an edited Excel
    gstrefund/common.py           dropdown lists, formats, helpers
    app.py                        web page

Upload together (the tool works out which file is which):
- GSTR-2B (Excel or JSON), one per month
- GSTR-1 (JSON), one per month
- Tally purchase register, HSN-wise (Excel) - gives HSN, rate and category for purchases
- Tally sales register, HSN-wise (Excel) - gives HSN for sales (optional; without it the tool uses the GSTR-1 HSN summary where only one code has that rate)
- GSTR-3B reversal amounts (Table 4(B)(1) and 4(B)(2)) are typed on the page

What it does (inward):
1. Reads every 2B sheet. B2B bills with ITC available = Yes go in. Bills that 2B marks as SEZ supplies, and every item of the other sheets
   (notes, amendments, ISD, imports, SEZ goods, e-commerce, unknown sheets) become **cards for the CA** - unless 2B says the credit is not
   available, rejected or reversed (those are only listed). Purchases in the register without a GSTIN also become cards (one per party).
2. Each card: **Enter**, **Leave out**, or **Edit** then enter (type, document, number, date, port, HSN, rate, category, amounts).
   Enter builds the 1A row: amendments replace the original invoice; notes become Credit/Debit Note rows; ISD (no HSN/rate, taxable value typed);
   imports with port code; parties without GSTIN as reverse charge (unregistered) or import of services, tax worked out from the rate when the bill has none.
   Decisions are kept per client and used again next month.
3. Matches each 2B bill to the register (GSTIN + invoice no.; else supplier + date + amounts when exactly one bill fits).
   Cross-check column by column (taxable value, IGST, CGST, SGST, cess, Rs 1 each); identical register lines are checked against 2B / GSTR-1
   (listed only when the return does not confirm them).
4. Splits by HSN / rate / category from the register; the 2B totals are always kept.
5. Category from the stock group (or the stock-group page), 17(5) default No with hints, eligibility (capital goods no; input services from Nov 2026).
   The tool's rules are listed for the CA to confirm once per client.
6. HSN by supplier: type an HSN once for a supplier whose register lines have none; kept for next month.
7. Runs every check of the utility's macro (v3.0) with its own messages, including how it marks every line of a document and skips the
   duplicate check while any document has a "same across" mark. Fills or locks what the utility does (own GSTIN, port only for imports of goods,
   no HSN/rate for ISD, no 2B period for import of services / unregistered reverse charge, B2COTH for B2C-Small).
8. JSON in the macro's layout only when no line breaks a rule. Excel: Statement 1A, then CA decisions, For review (cross-check), Problems
   (utility errors), Not entered. Fix and upload the Excel again to re-check.

Page order: 1. decisions, 2. cross-check, 3. utility errors - each step can change what the next one sees.

Command line:

    python3 -m gstrefund 2b.xlsx gstr1.json purchase_register.xlsx sales_register.xlsx -o out --rvsl 0,0,0,0 --rvsl-oth 0,0,0,0
    python3 -m gstrefund out.xlsx -o out        # after fixing the Excel

Tests: `python3 tests/make_sim.py /tmp/sim`, then `python3 tests/test_v3.py /tmp/sim`, `python3 tests/test_app_slots.py /tmp/sim`, `python3 tests/test_sales_blank_hsn.py`, `python3 tests/test_invoice_fallback.py`.
Full check (every feature, every macro rule, the page): `python3 tests/make_sim_full.py /tmp/simfull && python3 tests/test_full.py /tmp/simfull`

Not yet tested on the GST portal. The old format (utility v2.0) was removed; it is in the git history before this change.

## Run locally

    pip install -r requirements.txt
    python3 app.py     # open http://localhost:5050

Do not commit client files (GSTR-2B, GSTR-1, registers, generated JSON).

## Hosting (Render)
Build command: `pip install -r requirements.txt`
Start command: `gunicorn app:app --workers 1 --timeout 120`
Environment variable: `APP_PASSWORD` = a long password (the page then asks for a login; username can be anything).
Keep the repository private. Uploaded files are processed in temporary storage; do not rely on the server to keep them.
