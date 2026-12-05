# GST refund tool - Statement 1A

**New format (offline utility v3.0, from 1 Dec 2026)** - `stmt1a_v3.py`, web page at `/`.

Upload together (the tool works out which file is which):
- GSTR-2B (Excel or JSON), one per month
- GSTR-1 (JSON), one per month
- Tally purchase register, HSN-wise (Excel) - gives HSN, rate and category for purchases
- Tally sales register, HSN-wise (Excel) - gives HSN for sales (optional; without it the tool uses the GSTR-1 HSN summary where only one code has that rate)
- GSTR-3B reversal amounts (Table 4(B)(1) and 4(B)(2)) are typed on the page

What it does:
1. Builds one line per document + HSN + rate + category (inward A-U, outward V-AF of the utility).
2. Matches each 2B invoice to the register (GSTIN + invoice no., ignoring case, punctuation and leading zeros). The 2B amounts are always kept; the register gives the split.
3. Fills what the utility fills itself (own GSTIN for imports/unregistered reverse charge, NA 2B period, B2COTH for B2C-Small, capitals, 0 for blank taxes).
4. Category from the stock group (Fixed Asset = Capital Goods, Services = Input Services, else Inputs); 17(5) defaults to No with a hint when an item looks blocked;
   Eligible ITC: Inputs yes; Capital Goods no; Input Services only for credit availed from Nov 2026 (2B period used as the date availed).
5. Runs the utility's own checks (same messages), including the cross-line rules (duplicates, same date / type / name / port / 2B period across a document).
6. Writes the JSON in the layout of the utility's macro (version 3.0) only when no line breaks a rule.
7. Excel output: the sheet "Statement 1A" is in the utility's column order (paste into the utility at row 20 to run its own validation),
   plus "Problems", "For review", "Not entered (CA)" and "Totals". Fix the red rows and upload the Excel again to get the JSON.
8. Remembers each supplier's HSN / rate / category per client (folder `client_data/`, set `CLIENT_DATA` on a server) to fill invoices missing from next month's register.

Defaults agreed with the CA: credit/debit notes are not entered; B2C-Small, ISD, imports, SEZ, e-commerce and amendments are held for the CA. Switches on the page enter notes and B2C-Small.

Command line:

    python3 stmt1a_v3.py 2b.xlsx gstr1.json purchase_register.xlsx sales_register.xlsx -o out --rvsl 0,0,0,0 --rvsl-oth 0,0,0,0
    python3 stmt1a_v3.py out.xlsx -o out        # after fixing the Excel

Tests (simulated client, one case per rule): `python3 tests/make_sim.py /tmp/sim && python3 tests/test_v3.py /tmp/sim`

Not yet tested on the GST portal. The old format (utility v2.0) is still at `/v2` (`gst1a.py`).

## Run locally

    pip install -r requirements.txt
    python3 gst1a_app.py     # open http://localhost:5050

Old format notes: credit/debit notes are ignored by default (CA instruction); use `--include-notes` on the command line of gst1a.py to enter them.

Do not commit client files (GSTR-2B, GSTR-1, registers, generated JSON).

## Hosting (Render)
Build command: `pip install -r requirements.txt`
Start command: `gunicorn gst1a_app:app --workers 1 --timeout 120`
Environment variable: `APP_PASSWORD` = a long password (the page then asks for a login; username can be anything).
Keep the repository private. Uploaded files are processed in temporary storage; do not rely on the server to keep them.
