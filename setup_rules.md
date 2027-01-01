# Setup rules (Statement 1A)

Everything needed before the tool starts filling 1A.

- The screens, and every error on them: [tool_order.md](tool_order.md)
- Rules for each inward column: [inward.md](inward.md)
- HSNs to ask about under 17(5): [17(5)_list.md](17%285%29_list.md)
- GST rates by date: [GST_list.md](GST_list.md)

Each setup error appears only on the screen where it's fixed, and must be fixed there. None of them reach the review.

- [1. Common rules](#1-common-rules): whole 1A, inward and outward
- [2. Inward setup](#2-inward-setup): 2B, purchase register, master and 17(5) list
- [3. Register headings](#3-register-headings): agreed, not built yet
- [4. Parked](#4-parked)

## 1. Common rules

These apply to the whole claim, both inward and outward.

### Client
Screen: [Clients](tool_order.md#screen-1-clients)

1. Any number of clients can be added, by GST name and GSTIN.
2. The GST name is required.
3. The GSTIN is required, must be in a valid format, and its check digit must match.
4. The same GSTIN can't be added twice.
5. Monthly filers only.
6. A client can be removed, with all their claims, files, master and 17(5) list. It can't be undone.

### Claim period
Screen: [New claim](tool_order.md#screen-3-new-claim)

1. The client picks the months, From and To. If none are picked, the 2Bs give them, from the first to the last. 1A shows them as mmyyyy.
2. No month can be before July 2017 or in the future.
3. The months must be continuous, so a month in between needs its 2B too. If that month can't be claimed, the months on either side need separate claims. A claim can cross financial years ([Circular 135/05/2020](https://www.gstcouncil.gov.in/sites/default/files/2024-06/circular_refund_135_5_2020.pdf)).
4. A month can be in only one claim.
5. Once a period is filed, no claim is allowed for an earlier period ([Circular 125/44/2019, para 8](https://gstcouncil.gov.in/sites/default/files/2024-06/circular-cgst-125.pdf)). The one exception is a fresh application after a deficiency memo. For that, open the same claim again with **Undo filed**.
6. You can skip months, but a skipped month can't be claimed once a later one is filed, by the same para.
7. Time limit: 2 years from each month's 3B due date (the 20th of the next month by default, and you can change it).

Rules 4, 5 and 6 need each client's past claims. The tool saves its own claims as Draft, Exported or Filed. Months claimed before using the tool are entered in the [client box](tool_order.md#claims).

### Every file
1. Every file must be readable and have the expected sheets and columns. The tool tells a 2B from a register by these.
2. A file with a problem isn't used until it's replaced or removed.
3. Unreadable cells count as blank and are listed in the export summary. They're never skipped silently. If the field is required, the blank also appears in the review.

## 2. Inward setup

These apply only to inward.

### GSTR-2B
Screen: [New claim](tool_order.md#screen-3-new-claim)

1. Every month in the claim needs its 2B. If the portal gives a month in several files, all of them are uploaded.
2. Two files can't have the same invoice, as that means one was uploaded twice.
3. Every 2B must have the client's GSTIN.
4. The month and GSTIN come from the "Read me" sheet. If the 2B doesn't have one, they come from the file name, such as `032025_<GSTIN>_GSTR2B`. The file is refused only if neither has them.
5. A 2B holding a document dated after its month is refused, as it's the wrong month's.
6. From Oct 2024, you tick that the 2B is the final one, made after the IMS actions, not the draft.
7. Only the B2B and B2B-CDNR sheets are used. Rows in the other sheets are left out and listed in the export summary, including any that amend a document in this claim.

### Purchase register
Screen: [New claim](tool_order.md#screen-3-new-claim)

1. It's optional. Without one, every invoice uses 2B and the master, and you type only what's blank, in the review sheet.
2. Several registers can be uploaded, including nearby months, because an invoice can be booked in a different month from its 2B.
3. The same register can't be uploaded twice, as that would double its items.
4. You tick that the register belongs to this client. It has only the supplier's GSTIN, so the tool can't check this.
5. An invoice entered more than once in it is [found and used once](tool_order.md#4-compare-the-totals). The register itself isn't changed.
6. If the register doesn't cover some 2B dates, they're listed in the export summary.

### Master
Screen: [Client box](tool_order.md#master). Columns: Supplier GSTIN, Supplier Name, HSN, Category.

1. One master per client. It's uploaded in the client box, not with each claim, and can also start empty. A row repeated exactly is kept once. Uploading it again only adds the new rows; nothing already there is removed.
2. Key = Supplier GSTIN + HSN, because the same client may buy the same HSN for different uses from different suppliers.
3. The client or CA decides once, and it's saved and reused every month.
4. The tool never guesses the category of goods. SAC 99 is always Input Services.
5. If a supplier + HSN isn't in the master, the client enters it in the review sheet. It's rechecked, and added to the master if it passes.
6. Every cell can be edited, and rows can be added or removed, by hand. Claims already exported or filed don't change, and neither do rows the client changed by hand in a draft.
7. The category can be changed on one row in the review without changing the master.
8. Supplier GSTIN must be valid and not the client's own. HSN must be 4, 6 or 8 digits.
9. Category must be Inputs, Input Services or Capital Goods, and must fit the HSN. Blocked ITC isn't entered here; it's handled under 17(5).
10. The same supplier + HSN listed twice with different categories must be fixed.

### 17(5) list
Screen: [Client box](tool_order.md#175-list)

1. The tool has a [built-in list](17%285%29_list.md) of HSNs to ask about. It isn't shown to the client.
2. The client box shows only the HSNs found in this client's claims, with their answers. It starts empty.
3. Each HSN is asked once for each client. The answer is added here after the recheck, and reused in later claims.
4. Every cell can be edited, and rows can be added or removed, by hand. Claims already exported or filed don't change.
5. Each HSN is listed only once, must be 4, 6 or 8 digits, and needs an answer: No, Yes or Partially.

## 3. Register headings

**Agreed, but not built yet.** Until it is, a register needs the headings the tool reads today (the last two columns below), and is refused with **Columns missing** without them. That includes Stock Group.

The tool has its own fixed headings, the same for both registers. Any register's columns are matched to them by meaning, and the client confirms them once.

### Fixed headings

| # | Fixed heading | Inward | Outward | Needed | Today, in the purchase register | Today, in the sales register |
|---|---|---|---|---|---|---|
| 1 | Invoice No. | Supplier's invoice number, to match with 2B | Client's own invoice number, to match with GSTR-1 | Yes | Inv/Ref No | Voucher No |
| 2 | Invoice Date | Date of that invoice | Date of that invoice | Yes | Inv/Ref Date | Voucher Date |
| 3 | Party Name | Supplier | Buyer | Optional | Party Name | Party Name |
| 4 | GSTIN | Supplier's | Buyer's. Blank for a B2C sale | Yes | GSTIN | GSTIN |
| 5 | Item Name | What was bought | What was sold, and to find its HSN in the master | Yes | Stock Item Name | Stock Item Name |
| 6 | Stock Group | To spot fixed assets | To suggest a missing HSN | Optional | Stock Group | Stock Group |
| 7 | HSN | HSN in 1A | HSN in 1A | Optional | HSN Code | HSN Code |
| 8 | Taxable Value | To match and split the invoice | To match and split the invoice | Yes | Amount | Amount |
| 9 | IGST | Each item's tax | To check with GSTR-1, and find the rate | At least one tax | IGST Amt | IGST Amt |
| 10 | CGST | Same | Same | At least one tax | CGST Amt | CGST Amt |
| 11 | SGST | Same | Same | At least one tax | SGST Amt | SGST Amt |
| 12 | IGST % | Rate. If it isn't there, tax ÷ value | Same | Optional | IGST % | IGST % |
| 13 | CGST % | Same | Same | Optional | CGST % | CGST % |
| 14 | SGST % | Same | Same | Optional | SGST % | SGST % |

### Steps

1. The client uploads a purchase or sales register.
2. The tool finds the heading row, and reads every column heading in it.
3. If the needed headings are ones the tool knows, or the client confirmed them before, the register is read straight away.
4. If not, a decision model such as Jev gets the fixed headings and the file's headings, and suggests a column for each fixed heading.
5. The client sees all of them in one list, each with a dropdown of all the file's columns, changes any that are wrong, and confirms once.
6. The tool checks what's inside the columns picked. If one looks wrong, the list stays open with the error beside it.
7. The headings are saved for that client, and the register is read.

### Rules

1. Only heading names go to the model, never any rows.
2. Nothing is read into the claim until the client confirms.
3. If the model isn't sure, that heading is left blank for the client to pick. If the model can't be reached, the same list opens with the unmatched ones blank.
4. One column can't be used for two headings. Columns that aren't needed are ignored.
5. **Not in my file** is in the dropdown of every heading except the five always needed: Invoice No., Invoice Date, GSTIN, Item Name and Taxable Value. The client has to pick it. It's never picked for them.
6. What happens without a column:

   | Not in the file | What the tool does |
   |---|---|
   | Party Name | Goes by the GSTIN, which does the matching. The name is mainly to show who it is |
   | HSN | Fills it from the master if it can, and asks for the rest in the review. When the client picks this, the tool says there may be many to type, and that exporting the register again with HSN is usually quicker |
   | IGST, or CGST and SGST | Takes it as 0. If 2B or GSTR-1 does have that tax on a bill, its tax is used where the bill has one rate. With several rates, the client corrects it in the review |
   | Stock Group | In the purchase register, fixed assets can't be spotted, so the tool warns the client to check for them. In the sales register, there are only fewer HSN suggestions |
   | IGST %, CGST %, SGST % | Works the rate out as tax ÷ value |

7. At least one tax is needed: IGST, or CGST and SGST together. CGST can't be there without SGST, or SGST without CGST.
8. In the purchase register, Invoice No. must be the supplier's number, not the client's own voucher number.
9. The purchase and sales registers are saved separately.
10. If a saved heading changes later, the list opens again with the others filled.

### Checks after confirming

| Column | Must be |
|---|---|
| Invoice Date | Dates |
| GSTIN | 15-character GSTINs, or blank |
| HSN | 4, 6 or 8 digits, or blank |
| Taxable Value and taxes | Numbers, and the value × a GST rate gives the tax. This catches an amount that includes tax |

The file stops only if most of a column is wrong. A few bad cells become errors in the review, as now.

### Needed before building

- An account and a key for the model, and a check of its own price and privacy pages.
- Sample registers from other clients, with only the heading row and a few made-up rows.

## 4. Parked

- **3B rules:** see [3B check](tool_order.md#3b-check).
- **2B's other sheets, and invoice types other than Regular** (such as SEZ and deemed export): to be decided together. Until then, they aren't filled into 1A.
- **Outward setup and sales register:** now in [outward_tool_order.md](outward_tool_order.md#step-1-upload).
- **Masters with other headings:** to be matched in the same way as the [registers](#3-register-headings), if clients need it.
