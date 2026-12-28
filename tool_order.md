# Unified order (Statement 1A)

The order in which the tool fills 1A. It covers **inward** for now (2B sheets B2B and B2B-CDNR). Outward will be added later.

- Rules for each column, A to U: [inward.md](inward.md)
- Setup rules in full: [setup_rules.md](setup_rules.md)

| Status | Stops the export? | Client must |
|---|---|---|
| **Error** | Yes | Fix it |
| **To confirm** | Yes | Check and answer. The answer is saved and not asked again |
| **Warning** | No | Only look |

Every case is listed in [All cases](#all-cases).

## Inward

### Step 1: Setup

| What | In brief | Full rules |
|---|---|---|
| Client and claim period | GSTIN, From and To months | [Common rules](setup_rules.md#1-common-rules) |
| GSTR-2B | One for each month in the claim | [GSTR-2B](setup_rules.md#gstr-2b) |
| Purchase register | One or more, optional | [Purchase register](setup_rules.md#purchase-register) |
| Master | One per client, saved and reused | [Master](setup_rules.md#master) |

### Step 2: Start with 2B
Take each invoice or note and fill:

| 1A field | From 2B | Rule | Error if | To confirm if |
|---|---|---|---|---|
| Type of Inward Supply | Supply Attract Reverse Charge | N → Inward Supplies from Registered Persons. Y → Inward Supplies liable to Reverse Charge (Registered Persons) | Blank, or not Y/N | – |
| GSTIN of Supplier / Self GSTIN | GSTIN of supplier | Copied | Blank, wrong format, check digit doesn't match, or the client's own GSTIN | – |
| Name of Supplier | Trade/Legal name | Copied, without `"` and `/` | Blank, or over 100 characters | – |
| Type of Document | B2B: the sheet. B2B-CDNR: Note type | B2B → Invoice/Bill of Entry. B2B-CDNR → Credit Note or Debit Note | Note type is blank or something else | – |
| No./B/E No. | Invoice number / Note number | Copied | Blank, just 0, over 16 characters, or has anything except letters, digits, `/` and `-` | – |
| Port Code | – | Always blank | – | – |
| Date | Invoice Date / Note date | dd-mm-yyyy | Blank, invalid, before 01-07-2017, in the future, or after the To period | Before the From period |
| GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet) | mm-yyyy | Blank, or wrong format | – |

**Amounts:** remove commas, round to 2 decimals and make credit notes positive. A minus amount on an invoice or debit note, or more than 15 digits, is an error.

**2B fields are locked.** Only a cell with an error is unlocked for the client to correct, and the old and new values are recorded.

### Step 3: Find its items in the register
Match by GSTIN + invoice number + financial year:

| Key part | 2B | Register |
|---|---|---|
| GSTIN | GSTIN of supplier | GSTIN |
| Invoice number | Invoice number / Note number | Inv/Ref No (not Voucher No) |
| Financial year | From Invoice Date / Note date | From Inv/Ref Date (not Voucher Date) |

Skip the register's grand total row.

| Result | What happens |
|---|---|
| Found | Go to step 4 |
| Close match (such as `101` and `INV-101`) | Client confirms |
| **Not found** | Error until the client does one of the following |
| In the register but not in 2B | Only listed; not added to 1A |

**If not found, the client can:**
1. Upload another register (another month, expenses, or credit/debit notes).
2. Link it to a register entry by hand.
3. Continue with 2B and the master. The invoice skips step 4, unless items are entered by hand.
4. Leave the invoice out of 1A.

If no register was uploaded at all, every invoice goes straight to option 3.

### Step 4: Check the total
The items' taxable value and taxes must add up to 2B. If not, show "Amount differs" (error) and stop for that invoice. This also applies to items entered by hand. Differences of up to ₹1 are ignored.

The client corrects the items (add, remove or change) until the total matches 2B, or leaves the invoice out.

### Step 5: HSN and Category

| Field | 1st | 2nd | If both fail |
|---|---|---|---|
| **HSN/SAC** | Register, for each item | Master, by supplier. One HSN → suggested, client confirms. Several → client picks | Client enters it |
| **Category of Inward Supplies** | SAC 99 → always Input Services | Master, by Supplier GSTIN + HSN | Client enters it in the tool, and it's saved to the master |

**Error if:** HSN isn't 4, 6 or 8 digits, Category is blank, SAC 99 has another category, or goods are marked Input Services.

### Step 6: Tax Rate
**1st choice, the register:** IGST %, or CGST % + SGST % when the two are equal.

**Otherwise, calculate it** as tax ÷ taxable value (cess not included):

| When | Figures used |
|---|---|
| Invoice isn't in the register | 2B total |
| Register has no rate, or it's blank | One item → 2B. Several items → each item's tax ÷ Amount |
| CGST % and SGST % aren't equal | Same as above; client confirms the rate |

**Then check the calculated rate:**

| Result | What the tool does |
|---|---|
| Normal slab for that invoice date | Prefills it, labelled "calculated" |
| Slightly off due to rounding | Prefills the nearest slab |
| Not a slab | "Unusual tax rate"; client confirms |

**Unusual tax rate** (not a slab), wherever the rate came from:

| Rate came from | Question | What happens |
|---|---|---|
| The whole invoice's 2B total | Mixed or odd? | **Mixed:** client enters each item's HSN, rate and value, and the invoice is split. **Odd:** client accepts the rate or types the correct one |
| A single item in the register | Accept or correct? | It's one item, so it can't be mixed |

**Mixed invoices:**

| Case | What happens |
|---|---|
| In the register | Each item gets its own rate, so the tool splits it automatically |
| Not in the register, rate isn't a slab | Client is asked "Mixed or odd?" |
| Not in the register, rate looks normal | May be hidden. If the supplier has more than one HSN in the master, the tool asks "More than one item?" |

For items entered by hand, the tool calculates the tax as value × rate, as IGST or CGST + SGST, whichever 2B shows.

**Error if:** blank or invalid. Written as `18`, not `18%`.

### Step 7: Make the 1A rows
Items with the same HSN, rate and category go into one row.

| 1A field | One row | Split into rows | Error if | To confirm if |
|---|---|---|---|---|
| Taxable Value | 2B | Register (Amount), for each row | Blank, or less than the GST amount | – |
| Integrated Tax | 2B | Register, for each row | Filled along with Central or State/UT Tax, or all three are blank | Doesn't match value × rate |
| Central Tax and State/UT Tax | 2B | Register, for each row | Only one of them is filled | Doesn't match value × rate, or the two differ |
| Cess, if any | 2B | 2B; client says which row | – | – |

- Supplier and invoice details from step 2 are repeated on every split row.
- Split rows must add up to the 2B total. Small rounding differences are adjusted on the largest row.
- If items were entered by hand, their figures take the register's place.
- Taxes that don't apply stay blank, not 0.
- If the client later changes an HSN, rate or category and two rows of one invoice become the same, the tool merges them automatically.
- Differences of up to ₹1 aren't raised in "To confirm".

### Step 8: Total Tax Paid
Add up only the taxes that apply:
- **IGST invoice:** IGST, plus cess if any
- **CGST + SGST invoice:** CGST + SGST, plus cess if any

### Step 9: 17(5) and eligibility
The client picks the 17(5) answer for each row, and the tool fills the rest:

| ITC Not Available u/s 17(5) | Eligible for ITC | Amount of Eligible ITC |
|---|---|---|
| No | Yes | Total Tax Paid |
| Yes | No | 0 |
| Partially | Partially | Client enters the allowed part |

- If 2B says ITC Availability = No, Eligible for ITC is No and the amount is 0.
- **Error:** any of the three is blank, the amount is more than Total Tax Paid, or 17(5) and Eligible for ITC don't agree.

### Step 10: Final check
Number the rows (Sr. No.), recheck every rule above, then check all rows together:

| Rule | What it means | Result |
|---|---|---|
| Same document | Same GSTIN, document type, number and financial year = one document | Tool groups them |
| Details must match | All rows of a document need the same supply type, name, date and 2B period | Error |
| Same invoice twice in 2B | The same document comes in twice, such as in two months. It isn't merged, as that would double the ITC. Client leaves out the wrong copy | Error |
| No duplicate rows | One document can't repeat the same HSN/SAC, tax rate and category. Already merged in step 7; checked again for safety | Error |
| No shared note numbers | A credit note and a debit note from the same GSTIN can't have the same number in one financial year | Error |
| Row limit | Up to 9,991 rows in one file | Error |
| Totals | Invoices and debit notes are added; credit notes are subtracted | Tool calculates |

### Step 11: Export
Create the JSON only when no errors and nothing to confirm are left. Warnings don't stop it.

## All cases

### Errors

**Setup and files**

| # | Heading | When |
|---|---|---|
| 1 | Not a monthly filer | Client files quarterly |
| 2 | Client GSTIN invalid | Blank or wrong format |
| 3 | Claim period invalid | From is after To, before July 2017, or a future month |
| 4 | Month already claimed | A month is in another claim |
| 5 | Earlier than a filed claim | A later period is already filed |
| 6 | Time limit over | More than 2 years from the month's 3B due date |
| 7 | 2B missing | A month in the claim has no 2B |
| 8 | 2B outside the period | Its month isn't in the claim |
| 9 | 2B uploaded twice | Same month again |
| 10 | 2B of another GSTIN | Not the client's |
| 11 | Wrong month's 2B | It has a document dated after its month |
| 12 | File can't be used | Unreadable, or expected columns are missing |
| 13 | Master has two categories | Same supplier + HSN listed with different categories |

**2B details**

| # | Heading | When |
|---|---|---|
| 14 | Reverse charge unclear | Blank, or not Y/N |
| 15 | Supplier GSTIN invalid | Blank, wrong format, or check digit doesn't match |
| 16 | Supplier GSTIN is client's own | Both are the same |
| 17 | Supplier name invalid | Blank or over 100 characters |
| 18 | Note type unclear | Not Credit Note or Debit Note |
| 19 | Document number invalid | Blank, just 0, over 16 characters, or has other symbols |
| 20 | Date invalid | Blank, not a real date, before 01-07-2017, in the future, or after To |
| 21 | 2B period invalid | Blank or wrong format |
| 22 | Amount invalid | Taxable Value is blank, any amount has over 15 digits, or a minus amount is on an invoice or debit note |

**Register, HSN, rate and category**

| # | Heading | When |
|---|---|---|
| 23 | Not found | Invoice isn't in any register |
| 24 | Amount differs | Items don't add up to 2B |
| 25 | HSN missing or invalid | Blank, or not 4, 6 or 8 digits |
| 26 | Category missing | Not in the master and not entered |
| 27 | Category doesn't fit HSN | SAC 99 isn't Input Services, or goods are |
| 28 | Tax rate missing or invalid | Blank or not a valid number |

**Tax and ITC**

| # | Heading | When |
|---|---|---|
| 29 | Tax more than value | GST is higher than Taxable Value |
| 30 | IGST and CGST/SGST both filled | Only one side is allowed |
| 31 | No tax filled | IGST, CGST and SGST are all blank |
| 32 | CGST or SGST missing | Only one of them is filled |
| 33 | 17(5) not answered | Blank |
| 34 | Eligible ITC missing | Eligibility or its amount is blank |
| 35 | Eligible ITC too high | More than Total Tax Paid |
| 36 | 17(5) and eligibility don't agree | 17(5) is Yes but eligible is Yes or Partially, or 17(5) is Partially but eligible is Yes |

**Across rows**

| # | Heading | When |
|---|---|---|
| 37 | Document details differ | Supply type, name, date or 2B period differ within one document |
| 38 | Same invoice twice in 2B | The same document comes in twice |
| 39 | Duplicate row | Same document, HSN, rate and category (safety check) |
| 40 | Shared note number | A credit note and a debit note have the same GSTIN, number and year |
| 41 | Too many rows | More than 9,991 |

### To confirm

| # | Heading | When | Client's answer |
|---|---|---|---|
| 1 | Is this the final 2B? | From Oct 2024 | Yes, or upload the final one |
| 2 | Is this register for this client? | On upload | Yes or No |
| 3 | Close match | Number is similar, such as `101` and `INV-101` | Accept or reject |
| 4 | HSN from master | No HSN from the register; supplier has one HSN in the master | Accept or change |
| 5 | Choose the HSN | Same, but supplier has several | Pick one |
| 6 | Unusual tax rate | Rate isn't a slab for that date | Mixed or odd; for a single register item, accept or correct |
| 7 | More than one item? | Not in the register, rate looks normal, but supplier has several HSNs in the master | Yes (enter the items) or No |
| 8 | CGST % and SGST % differ | In the register | Accept the calculated rate or correct it |
| 9 | Which row has the cess? | Invoice is split and has cess | Pick the row |
| 10 | Date before the claim period | Before the From month | Accept or leave out |
| 11 | Tax doesn't match rate | Tax isn't value × rate | Accept or leave out |
| 12 | CGST and SGST amounts differ | In the row | Accept or leave out |

### Warnings

| # | Heading | When |
|---|---|---|
| 1 | Register doesn't cover some dates | Some 2B dates are outside it |
| 2 | Amended document left out | Another 2B sheet amends a document in this claim |

### Only listed

| # | Heading | When |
|---|---|---|
| 1 | Unreadable cells | Counted as blank |
| 2 | Rows in other 2B sheets | Not used |
| 3 | In the register but not in 2B | Not added to 1A |
| 4 | Left out by the client | Removed from 1A; can be brought back |

## Parked for the end of inward
- Reversals. The utility won't create its JSON while these are blank.
- Net ITC comparison.

## Still open
- Can the client change the category on one invoice item without changing the master?
- The full list of GST slabs by date.
- B2B-CDNR may need Tally's credit/debit note registers.
- The matching in step 3 isn't tested on real files yet.
