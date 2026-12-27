# Unified order (Statement 1A)

The order in which the tool fills 1A. It covers **inward** for now (2B sheets B2B and B2B-CDNR). Outward will be added later.

- Rules for each column, A to U: [inward.md](inward.md)
- Setup rules in full: [setup_rules.md](setup_rules.md)

**Error** = stops the export. **Warning** = client only needs to look.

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

| 1A field | From 2B | Rule | Error if | Warning if |
|---|---|---|---|---|
| Type of Inward Supply | Supply Attract Reverse Charge | N → Inward Supplies from Registered Persons. Y → Inward Supplies liable to Reverse Charge (Registered Persons) | Blank, or not Y/N | – |
| GSTIN of Supplier / Self GSTIN | GSTIN of supplier | Copied | Blank, wrong format, or the client's own GSTIN | Looks mistyped (check digit doesn't match) |
| Name of Supplier | Trade/Legal name | Copied, without `"` and `/` | Blank, or over 100 characters | – |
| Type of Document | B2B: the sheet. B2B-CDNR: Note type | B2B → Invoice/Bill of Entry. B2B-CDNR → Credit Note or Debit Note | Note type is blank or something else | – |
| No./B/E No. | Invoice number / Note number | Copied | Blank, just 0, over 16 characters, or has anything except letters, digits, `/` and `-` | – |
| Port Code | – | Always blank | – | – |
| Date | Invoice Date / Note date | dd-mm-yyyy | Blank, invalid, before 01-07-2017, in the future, or after the To period | Before the From period |
| GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet) | mm-yyyy | Blank, or wrong format | – |

**Amounts:** remove commas, round to 2 decimals and make credit notes positive. A minus amount on an invoice or debit note, or more than 15 digits, is an error.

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
The items' taxable value and taxes must add up to 2B. If not, show "Amount differs" (error) and stop for that invoice. This also applies to items entered by hand.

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
| CGST % and SGST % aren't equal | Same as above, plus a warning |

**Then check the calculated rate:**

| Result | What the tool does |
|---|---|
| Normal slab for that invoice date | Prefills it, labelled "calculated" |
| Slightly off due to rounding | Prefills the nearest slab |
| Not a slab | Asks the client whether it's mixed or odd |

**Mixed invoices:**

| Case | What happens |
|---|---|
| In the register | Each item gets its own rate, so the tool splits it automatically |
| Not in the register, rate isn't a slab | Client says whether it's mixed. If yes, they enter each item's HSN, rate and value |
| Not in the register, rate looks normal | May be hidden. If the supplier has more than one HSN in the master, the tool asks "Does this invoice have more than one item?" |

**Error if:** blank or invalid. Written as `18`, not `18%`. **Warning if:** unusual rate.

### Step 7: Make the 1A rows
Items with the same HSN, rate and category go into one row.

| 1A field | One row | Split into rows | Error if | Warning if |
|---|---|---|---|---|
| Taxable Value | 2B | Register (Amount), for each row | Blank, or less than the GST amount | – |
| Integrated Tax | 2B | Register, for each row | Filled along with Central or State/UT Tax, or all three are blank | Doesn't match value × rate |
| Central Tax and State/UT Tax | 2B | Register, for each row | Only one of them is filled | Doesn't match value × rate, or the two differ |
| Cess, if any | 2B | 2B; client says which row | – | – |

- Supplier and invoice details from step 2 are repeated on every split row.
- Split rows must add up to the 2B total. Small rounding differences are adjusted on the largest row.
- If items were entered by hand, their figures take the register's place.
- Taxes that don't apply stay blank, not 0.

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
- **Error:** any of the three is blank, or the amount is more than Total Tax Paid.
- **Warning:** 17(5) and Eligible for ITC don't agree.

### Step 10: Final check
Number the rows (Sr. No.), recheck every rule above, then check all rows together:

| Rule | What it means | Result |
|---|---|---|
| Same document | Same GSTIN, document type, number and financial year = one document | Tool groups them |
| Details must match | All rows of a document need the same supply type, name, date and 2B period | Error |
| No duplicate rows | One document can't repeat the same HSN/SAC, tax rate and category. Client combines them or removes one | Error |
| No shared note numbers | A credit note and a debit note from the same GSTIN can't have the same number in one financial year | Error |
| Row limit | Up to 9,991 rows in one file | Error |
| Totals | Invoices and debit notes are added; credit notes are subtracted | Tool calculates |

### Step 11: Export
Create the JSON only when no errors are left. Warnings don't stop it.

## Parked for the end of inward
- Reversals. The utility won't create its JSON while these are blank.
- Net ITC comparison.

## Still open
- Can the client change the category on one invoice item without changing the master?
- The full list of GST slabs by date.
- B2B-CDNR may need Tally's credit/debit note registers.
- The matching in step 3 isn't tested on real files yet.
