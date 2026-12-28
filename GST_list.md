# GST rate list, by date

The rates the tool accepts as normal GST slabs. It's built into the tool, and used to calculate and check **Tax Rate**.

Where it fits: [tool_order.md](tool_order.md), step 5 of the tool's work. Column rules: [inward.md](inward.md).

Rates are the total: IGST, or CGST + SGST. Cess isn't included.

## How it's used

1. The tool takes the rate from the register, or calculates it from 2B. If the two agree on the value but not the tax, and 2B's tax works out to a rate in this list, 2B's rate is used.
2. It looks for that rate below, for the document's date.
3. **Main rate** for that date → accepted.
4. **Special rate** for that date → accepted only if the row's HSN fits. Otherwise it's the error "Unusual rate", as it may be a mixed invoice.
5. **Not in the list** for that date → the error "Unusual rate".

To clear that error, the client adds rows for the items, or types the rate from the bill. A typed rate is accepted if it gives 2B's tax.

**Which date:** Invoice Date for invoices. A **credit or debit note** may carry the old rate of its original invoice, so any rate valid on or before the Note date is accepted.

**Calculated rates:** if the tax agrees with a rate within ₹1, that rate is used. If more than one fits, as on small invoices, the nearest is used.

## Main rates

For all kinds of goods and services.

| Rate | From | To |
|---|---|---|
| 5% | 01-07-2017 | Still in force |
| 12% | 01-07-2017 | 21-09-2025 |
| 18% | 01-07-2017 | Still in force |
| 28% | 01-07-2017 | 21-09-2025 |
| 40% | 22-09-2025 | Still in force |

**So by date:**

| Document date | Main rates |
|---|---|
| 01-07-2017 to 21-09-2025 | 5, 12, 18, 28 |
| From 22-09-2025 | 5, 18, 40 |

## Special rates

Only for certain supplies.

| Rate | From | To | For | HSN/SAC |
|---|---|---|---|---|
| 0.1% | 23-10-2017 | Still in force | Goods sold to a merchant exporter | Any goods |
| 0.25% | 01-07-2017 | Still in force | Rough diamonds and rough precious stones | 7102, 7103, 7104 |
| 1.5% | 01-04-2019 | Still in force | Affordable housing (1% after the one-third land deduction) | 9954 |
| 1.5% | 01-10-2019 | Still in force | Job work on diamonds | 9988 |
| 1.5% | 18-07-2022 | Still in force | Cut and polished diamonds, and similar stones | 7102, 7104 |
| 3% | 01-07-2017 | Still in force | Gold, silver, platinum, jewellery, pearls | Chapter 71 |
| 6% | 01-04-2022 | Still in force | Bricks and roofing tiles, when the seller takes no ITC | 6815, 6901, 6904, 6905 |
| 7.5% | 01-04-2019 | Still in force | Other housing (5% after the one-third land deduction) | 9954 |
| 12% | 22-09-2025 | Still in force | Bricks and roofing tiles, when the seller takes ITC | 6815, 6901, 6904, 6905 |
| 28% | 22-09-2025 | 31-01-2026 | Pan masala and tobacco | 2106, 2401, 2402, 2403, 2404 |

## Not in the list, on purpose
- **0%:** a B2B invoice with no tax gives no ITC. It's shown in the review as "No tax".
- **1%, and composition 5% or 6%:** composition suppliers can't charge tax on an invoice.
- **65% of the normal rate:** for some motor vehicles leased before July 2017, for 3 years. Shown as unusual if it appears, and accepted once the client types it.

## Sources

| Rate | Notification, Central Tax (Rate) | Checked |
|---|---|---|
| 5, 12, 18, 28, 3 and 0.25% from 01-07-2017 | 1/2017 | Text read |
| 0.1% | 40/2017 (IGST: 41/2017) | Text read |
| 1.5% and 7.5% housing | 3/2019, in 11/2017 | Text read |
| 1.5% diamond job work | 20/2019 | Text read |
| 1.5% cut diamonds | 6/2022 | Text read |
| 6% bricks | 2/2022 | Text read |
| 5, 18, 40, 3, 0.25, 1.5 and 28% from 22-09-2025 | 9/2025 | Text read |
| 12% bricks from 22-09-2025 | 14/2025 | Text read |
| End of 28% on pan masala and tobacco | 19/2025 | Text read |
| Changes from 01-11-2026 | 2/2026 to 10/2026 | Summary only: items moved, no new rate |

Some texts were read as copies on taxguru.in, not on the CBIC site.

## To confirm
- That no **service** is still at 12% or 28% after 22-09-2025. The services notification, 15/2025, wasn't read.
- That 6% for bricks still runs under 2/2022 after 22-09-2025. The government's FAQ says it does.
- Review this list whenever a rate notification comes out.
