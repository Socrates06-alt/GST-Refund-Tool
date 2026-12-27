# Setup rules (Statement 1A)

Everything needed before the tool starts filling 1A. The filling steps are in [tool_order.md](tool_order.md), and the rules for each inward column are in [inward.md](inward.md).

**Error** = stops the export. **Warning** = client only needs to look.

- [1. Common rules](#1-common-rules): whole 1A, inward and outward
- [2. Inward setup](#2-inward-setup): 2B, purchase register and master
- [3. Parked](#3-parked)

## 1. Common rules

These apply to the whole claim, both inward and outward.

### Client
1. Monthly filers only.
2. The client's GSTIN is required and must be in a valid format.

### Claim period
1. You pick a From and a To month (mmyyyy). For one month, both are the same.
2. From must be on or before To, not before July 2017. Neither can be a future month.
3. The months must be continuous. A claim can cross financial years.
4. A month can be in only one claim.
5. Once a period is filed, no claim is allowed for an earlier period. *(To be confirmed on the GST portal.)*
6. You can skip months, but a skipped month can't be claimed once a later one is filed. *(To be confirmed on the GST portal.)*
7. Time limit: 2 years from each month's 3B due date (the 20th of the next month by default, and you can change it).

Rules 4, 5 and 6 need each client's past claims to be saved.

### Every file
1. Every file must be readable and have the expected columns.
2. Unreadable cells count as blank, and one card lists them. They're never skipped silently.

## 2. Inward setup

These apply only to inward.

### GSTR-2B
1. Every month in the claim needs one 2B.
2. No 2B from outside the period, and no month uploaded twice.
3. Every 2B must have the client's GSTIN.
4. A 2B holding a document dated after its month is refused (the wrong month was picked).
5. From Oct 2024, you're asked whether the 2B is the final one, made after the IMS actions, not the draft.
6. Only the B2B and B2B-CDNR sheets are used. Rows in the other sheets are left out and listed, with a warning if one amends a document in this claim.

### Purchase register
1. No purchase register: every invoice falls back to the master or to you.
2. If the register doesn't cover some 2B dates, you get a warning.
3. Several registers can be uploaded, including nearby months, because an invoice can be booked in a different month from its 2B.
4. You confirm the register belongs to the right client. It has only the supplier's GSTIN, so the tool can't check this.

### Master
Columns: Supplier GSTIN, Supplier Name, HSN, Category.

1. One master per client.
2. Key = Supplier GSTIN + HSN, because the same client may buy the same HSN for different uses from different suppliers.
3. The client or CA decides once, and it's saved and reused every month.
4. The tool never guesses the category of goods. SAC 99 is always Input Services.
5. If a supplier + HSN isn't in the master, the client enters the category in the tool, and it's saved for later use.
6. Category must be Inputs, Input Services or Capital Goods. Blocked ITC isn't entered here; it's handled under 17(5).
7. The same supplier + HSN listed twice with different categories is an error.

## 3. Parked

- **3B rules:** to be added at the end.
- **Outward setup:** to be added when outward starts.
