# GST refund tool - Statement 1A

Reads GSTR-2B (Excel) and GSTR-1 (JSON), builds Statement 1A, checks it against the portal utility's rules, and writes the upload JSON and an Excel copy.

Credit/debit notes are ignored by default (CA instruction); use `--include-notes` on the command line to enter them.

Run the upload screen:

    pip install flask python-calamine openpyxl
    python3 gst1a_app.py     # open http://localhost:5050

Status: old Statement 1A format (utility v2.0). Not yet tested on the portal; new format (from 1 Dec 2026) not yet added.
Do not commit client files (GSTR-2B, GSTR-1, generated JSON).
