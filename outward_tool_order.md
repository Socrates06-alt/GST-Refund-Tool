# Outward tool order (Statement 1A)

How the **outward** side of 1A is filled, step by step: what happens, which rules apply, and which errors can come. It's built, except the GSTR-1A, which waits for a sample file. The plan is in [outward_plan.md](outward_plan.md).

It works like the inward side, for monthly filers only. Whatever is the same on both sides is written once, in [tool_order.md](tool_order.md), and only linked here.

- [The flow](#the-flow)
- [Main rules](#main-rules)
- [What 1A needs](#what-1a-needs)
- [Client box: Outward master](#client-box-outward-master)
- [Step 1. Upload](#step-1-upload)
- [Step 2. Read and clean](#step-2-read-and-clean)
- [Step 3. Fill from GSTR-1](#step-3-fill-from-gstr-1)
- [Step 4. Match with the register](#step-4-match-with-the-register)
- [Step 5. Compare the amounts](#step-5-compare-the-amounts)
- [Step 6. Get the HSN](#step-6-get-the-hsn)
- [Step 7. Make the rows](#step-7-make-the-rows)
- [Step 8. B2C-Small](#step-8-b2c-small)
- [Step 9. Check](#step-9-check)
- [Step 10. Review](#step-10-review)
- [Step 11. Export](#step-11-export)
- [What the client reads](#what-the-client-reads)
- [Still open](#still-open)

## The flow

| Step | Screen | What happens | Errors shown there |
|---|---|---|---|
| 1 | New claim | Add GSTR-1 and the sales register | Files |
| 2 to 9 | No screen | Read, fill, match, compare, get the HSN, make the rows, check | – |
| 10 | Review | Check, and correct if needed | Invoices and rows |
| 11 | Export | Create the JSON, with both sides | Export |

## Main rules

1. **GSTR-1 is the base,** with the corrections in GSTR-1A if the client filed one. Only documents in them go into 1A. Nothing outside them can be added, even by hand.
2. **The sales register is mainly for the HSN,** and for how an invoice divides between its HSNs.
3. **Rows are filled by the rules, not corrected afterwards.** The same rules then check every row, as the client can change a cell.
4. **The tool never guesses.** If it can't fill a cell by the rules, the cell stays blank and becomes an error. A likely HSN is only suggested, and the client confirms it.
5. **An error stops the export** until it's corrected. A **note** (grey) is only information.
6. **Each error appears only on the screen where it's fixed.**
7. **Differences up to ₹1 are ignored** when amounts are compared. Only one check is to the paisa, as in the utility: the tax isn't more than the taxable value.

---

## What 1A needs

Each row of the outward side has 12 cells. Only the HSN isn't in GSTR-1.

| 1A field | Comes from | How it's filled |
|---|---|---|
| Sr. No. | – | The tool numbers the rows |
| Type of Outward Supply | The GSTR-1 table | B2B, B2C-Large or B2C-Small |
| Type of Document | The GSTR-1 table, and the note type | Invoice/Bill of Entry, Credit Note or Debit Note |
| No. | GSTR-1 | Copied. B2C-Small: `B2COTH` |
| Date | GSTR-1 | dd-mm-yyyy. B2C-Small: `01-07-2017` |
| **HSN/SAC** | **Sales register** | [Step 6](#step-6-get-the-hsn) |
| Taxable Value | GSTR-1 | Divided by the register if one rate has several HSNs |
| Tax Rate | GSTR-1 | Written as `18`, not `18%` |
| Integrated Tax | GSTR-1 | Blank if CGST + SGST applies |
| Central Tax | GSTR-1 | Blank if IGST applies |
| State/UT Tax | GSTR-1 | Blank if IGST applies |
| Cess | GSTR-1 | Blank if there's none |

1A has no place for the buyer's name or GSTIN, the place of supply, or the invoice value. The tool keeps the buyer's GSTIN for matching, and shows the buyer to help the client in the review.

---

## Client box: Outward master

A new part of the [client box](tool_order.md#screen-2-client-box), under **Master**, which has two lists: **Inward**, the category of each supplier's HSN, and **Outward**, this one. It keeps the HSN of each item, so it's asked only once.

Columns: Item, HSN, First found in.

- Upload it with **Upload master**, or use **Add row** and type. It can also start empty.
- The file needs two columns, **Item** and **HSN/SAC** (or HSN). Its other columns are ignored.
- Uploading adds to the list. An item already there with the same HSN is kept once.
- Rows of the file with an error are kept, and come first. They aren't used until they're corrected.
- An HSN typed, picked or confirmed in the review is added once it passes the recheck.
- Every cell can be edited, and rows can be added or removed, by hand.
- An item is the same if its name is the same, whatever the capitals and spaces.
- Changing it never affects claims already exported or filed.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | Item missing | Blank | Types it |
| 2 | HSN missing | Blank | Types it |
| 3 | HSN invalid | Not 4, 6 or 8 digits | Corrects it |
| 4 | Already in the list | The same item is there, while typing a row | Changes that row instead |
| 5 | Two HSNs | After an upload, the same item has different HSNs | Keeps the right one, and removes the others |
| 6 | Can't read the file | Damaged, locked with a password, or not an Excel file | Uploads the right file |
| 7 | Columns missing | Item or HSN/SAC isn't there | Uploads the right file |
| 8 | No rows in this file | It has only its headings | Fills it in, and uploads it again |

---

## Step 1. Upload

**Screen:** [New claim](tool_order.md#screen-3-new-claim), the same one as inward.

| File | Needed |
|---|---|
| **GSTR-1** (JSON or ZIP, from the portal) | For each month in the claim. If the portal gives a month in several files, all of them |
| **GSTR-1A** (JSON or ZIP, from the portal) | Optional. Only for a month in which the client filed one |
| **Sales register** | Optional. One or more |

**GSTR-1A** is a separate form that corrects the same month's GSTR-1, or adds sales missed in it. It's filed after GSTR-1 and before that month's 3B, and has been there since July 2024. GSTR-1's file doesn't show these corrections, so the client uploads it too.

**Credit and debit notes need no register.** They're usually few, and the client may not have one. They're filled from GSTR-1, and the client enters only their HSN, in the review.

**Rules**
1. Each month has a place for its GSTR-1, beside its 2B, and one for a GSTR-1A. The sales register has its own place.
2. **Upload files** still takes everything at once, and the tool tells which file is which:
   - A JSON file is a GSTR-1 or a GSTR-1A. What's inside says which.
   - The portal's ZIP can be uploaded as it is.
   - The sales and purchase registers have the same columns, so they're told apart by their title, "Sales Register" or "Purchase Register".
3. GSTR-1's month and GSTIN come from inside the file, not from its name.
4. If the client didn't pick the months, the 2Bs and GSTR-1s together give them.
5. Only a **filed** GSTR-1 is taken, as the amounts of one that isn't filed can still change.
6. The registers don't show the client's GSTIN. One tick, "These registers are for this client", covers the sales and purchase registers.
7. Without a sales register, the HSN of every document is asked in the review.

| # | File | Error | When | Client does |
|---|---|---|---|---|
| 1 | Any | Can't read the file | Damaged, or locked with a password | Uploads the right file |
| 2 | JSON or ZIP | Not a GSTR-1 | It's another JSON, such as a 2B or 3B, or a ZIP without one | Uploads the GSTR-1 |
| 3 | GSTR-1 | GSTR-1 missing | A month from From to To has none | Uploads it |
| 4 | GSTR-1, GSTR-1A | Not filed yet | It has no filing date | Files it on the portal, then uploads it again |
| 5 | GSTR-1, GSTR-1A | Uploaded twice | Two files of the same form have the same invoice for one month | Removes one |
| 6 | GSTR-1, GSTR-1A | Another GSTIN | It isn't the client's | Uploads the right file |
| 7 | GSTR-1, GSTR-1A | Before GST, Future month | Its month is before July 2017, or hasn't come yet | Removes it |
| 8 | GSTR-1, GSTR-1A | Already claimed, Too early | Its month is in another claim, or a later month is filed | Removes it |
| 9 | GSTR-1, GSTR-1A | Not in these months, Months not together | As for a [2B](tool_order.md#screen-3-new-claim) | Changes From or To, or removes it |
| 10 | GSTR-1, GSTR-1A | Wrong month | It has a document dated after its month | Uploads the right file |
| 11 | Register | Columns missing | A needed column isn't there | Uploads the full file |
| 12 | Register | Uploaded twice | The same file again, even with a new name | Removes one |
| 13 | Register | Client not ticked | – | Ticks it, or removes the file |

**Not errors:** no register at all, no GSTR-1A, a GSTR-1 month without sales, and a register without rate columns.

Registers with other headings will be matched by meaning, with the client confirming: see [register headings](setup_rules.md#3-register-headings). It isn't built yet.

---

## Step 2. Read and clean

**Rules**
1. **GSTR-1:** read only the tables in [step 3](#step-3-fill-from-gstr-1). Count the documents in every other table, for the export list.
2. **Sales register:** find the columns by name, and skip the title and the grand total.

   | Needed | Column in the sales register |
   |---|---|
   | Invoice number | **Voucher No** |
   | Date | **Voucher Date** |
   | Buyer | Party Name, GSTIN |
   | Item | Stock Item Name, Stock Group |
   | HSN | HSN Code |
   | Amounts | Amount, and the amount and % of IGST, CGST and SGST |

   Inv/Ref No isn't used: it's blank in a sales register. In a purchase register it's the other way round, as the supplier's number is there.
3. Remove extra spaces, hidden characters, and commas in amounts.
4. Change GSTINs to capitals, and dates to dd-mm-yyyy.
5. Round amounts to 2 decimals, and make credit note amounts plus.
6. An HSN that isn't 4, 6 or 8 digits, such as "BOX", counts as blank. It's kept as text, so a zero at the front isn't lost.
7. Unreadable cells count as blank, and are listed in the export summary.

**Errors:** none. What's missing shows in the review.

---

## Step 3. Fill from GSTR-1

Each document in these tables goes into 1A, with everything except its HSN:

| In GSTR-1 | Type of Outward Supply | Type of Document |
|---|---|---|
| Invoices to buyers with a GSTIN (Regular) | B2B | Invoice/Bill of Entry |
| Credit notes to them (Regular) | B2B | Credit Note |
| Debit notes to them (Regular) | B2B | Debit Note |
| Large invoices to buyers without a GSTIN, in another state | B2C-Large | Invoice/Bill of Entry |
| Credit and debit notes on those | B2C-Large | Credit Note or Debit Note |
| Other sales without a GSTIN, given only as totals | B2C-Small | Invoice/Bill of Entry. See [step 8](#step-8-b2c-small) |

**Rules**
1. Number and date are copied. A note has its own number and date, not those of its invoice.
2. GSTR-1 gives the value and taxes once for each tax rate. An invoice with two rates starts with two rows.
3. The tool doesn't work out which invoice is "large". It uses the table GSTR-1 has it in.
4. B2C-Large has only Integrated Tax.
5. Taxes that don't apply stay blank, not 0.
6. **If there's a GSTR-1A,** a document corrected in it replaces the one in GSTR-1, and one missed in GSTR-1 is added. From then on, "GSTR-1" in these rules means GSTR-1 with those corrections. The export summary lists them.

| Example | Invoice 101 |
|---|---|
| GSTR-1 | 10,000 |
| GSTR-1A | 12,000 |
| 1A | **12,000** |

**Not filled, only listed on the Export screen,** with how many and their value:

| In GSTR-1 | Why |
|---|---|
| Exports, SEZ, deemed exports, and any other invoice that isn't Regular | 1A has no type for them. SEZ and deemed exports are inside the B2B table, so they're told by their invoice type |
| Nil-rated, exempt and non-GST | Only totals, without documents |
| Advances | Only totals, without documents |
| Sales where the buyer pays the tax (reverse charge) | The client didn't charge this tax |
| The part of an invoice that's at 0% | It has no tax. The invoice's other items are filled. A document that's only at 0% is left out, and listed at the export |
| Amendments: corrections to an earlier month's document | Only listed for now. See [Still open](#still-open) |

**Errors**

| Error | When |
|---|---|
| Same invoice twice | The same document type, number and financial year comes twice, even in two months, or is in another claim of this client |
| Same note number | A credit note and a debit note have the same number in one financial year |

---

## Step 4. Match with the register

Each **invoice** is looked up in the sales register, in two rounds, so a close match never takes an entry that an exact one needs.

| Key | Exact match | Close match |
|---|---|---|
| Invoice number (register: Voucher No) | The same | The same after ignoring symbols, spaces, capitals and front zeros |
| Financial year, from the date | The same | The same |
| Buyer's GSTIN | Not in the key | The same |
| Taxable value | Not in the key | Within ₹1 |
| IGST, CGST, SGST | Not in the key | Each within ₹1 |

**Example of a close match:** GSTR-1 has `SF/007/24-25` and the register has `SF-7-24-25`.

**Why an exact match doesn't need the buyer's GSTIN:** the client issues these invoices, so a number comes only once in a financial year. If the GSTIN had to agree, one typing mistake in Tally would leave the HSN missing.

**Rules**
1. A register entry is used only once.
2. All lines with the same Voucher No and financial year are one entry.
3. If two entries could be the close match, none is used.
4. Credit and debit notes aren't matched, as the sales register doesn't have them. Their HSN is asked in the review.
5. B2C-Large has no buyer GSTIN, so its close match uses the other keys, and only entries without a GSTIN.
6. 1A always uses GSTR-1's number and date.
7. The client can't match by hand. Without a match, the HSN is asked in the review.

| Result | What happens |
|---|---|
| Exact match | The register's lines are used |
| Close match | The register's lines are used, with the note "Close match" |
| Exact match, but another buyer GSTIN | The register's lines are used, with the note "Buyer's GSTIN differs" |
| Only in GSTR-1 | It's filled, with its HSN missing |
| Only in the register | It isn't added. It's listed on the Export screen |

**Errors:** none

---

## Step 5. Compare the amounts

For each matched invoice, the register's lines are added up and compared with GSTR-1.

| # | What is found | What the tool does |
|---|---|---|
| 1 | The register is 2, 3 or more times GSTR-1, in value and in each tax, and **every line is repeated exactly** that many times | The lines are used once, with the note "Repeat removed" |
| 2 | The taxable value differs by more than ₹1 in any other way | Error: "Doesn't add up to GSTR-1" |
| 3 | The value agrees, and GSTR-1 has one tax rate | That rate is used for every line. If the register's rate or tax is different, the note "GSTR-1's tax used" |
| 4 | The value agrees, GSTR-1 has several rates, and the register's lines add up to each of them | Each line keeps its rate |
| 5 | The value agrees, GSTR-1 has several rates, but the lines don't add up to each of them | The rate of those lines is left blank. Error: "Rate unclear" |

**Example of 1:** GSTR-1 has an invoice of 50,000. The register has lines of 30,000 and 20,000, each entered twice, so it adds up to 1,00,000. 1A uses them once.

**Example of 3:** GSTR-1 has an invoice of 3,000 at 5%. The register has it at 18%. 1A gets 5%, as GSTR-1 is the base.

**Example of 5:** GSTR-1 has 10,000 at 12% and 5,000 at 18%. The register has one line of 15,000 at 18%. The tool can't tell which part is at 12%, so it asks.

**Rules**
1. Repeated lines are kept if they already add up to GSTR-1. The same item can be on a bill twice.
2. A line is repeated if its HSN, tax rate, value and taxes are the same as another's. The repeat is removed only from 1A, not from the client's books.
3. If the tax is right but under the wrong head (IGST instead of CGST and SGST), GSTR-1's head is used.
4. If part of the invoice is at 0%, the whole invoice is compared, with that part too. Then the 0% lines are left out of 1A. The value is also compared without the register's 0% lines, as GSTR-1 may have them in another table.
5. If the register has no rate columns, a line's rate is its tax ÷ its amount.

**Errors:** Doesn't add up to GSTR-1, Rate unclear

**Notes:** Repeat removed, GSTR-1's tax used

---

## Step 6. Get the HSN

An HSN belongs to an **item**, not to a stock group. The tool looks for it in this order, and stops at the first one it finds:

| # | Where | Example |
|---|---|---|
| 1 | The register line itself | The line has 640299 |
| 2 | The client's [outward master](#client-box-outward-master) | The client answered it in an earlier month |
| 3 | The same item on another line, in any sales register of this client, this month or earlier | "Sandal A" is blank here, but has 640299 on another invoice |
| 4 | Not found: it's asked | "HSN missing" |

**Credit and debit notes** have no register lines, so they go straight to number 4: the client enters their HSN by hand, with the help of a suggestion.

If number 3 finds two different HSNs for the same item, the tool doesn't pick. The error is "Choose the HSN", with a button for each.

### Suggestions
A suggestion is only offered, as a button such as **Use 640299** on the row's status, in a dropdown in its cell, and in the **Suggestions** list. Nothing is filled until the client clicks it.

| The document | The suggestion comes from | It's given only if |
|---|---|---|
| Has register lines | Other items in the same **Stock Group** | All of them with an HSN at that tax rate have the same one |
| Has no register lines: every note, and an invoice only in GSTR-1 | What the **same buyer** bought at that tax rate in this claim | There's only one HSN |

- If the buyer bought items with several HSNs at that rate, the error is "Choose the HSN", with a button for each, and the same HSNs in a dropdown in the cell. It's the same for an item sold at several rates, if each rate suggests another HSN.
- "Primary" isn't a stock group: it's what Tally shows for an item without one. It gives no suggestion.
- A buyer without a GSTIN gives no suggestion.
- **Suggestions,** a button at the top of the sheet, shows how many there are, such as **Suggestions 5**. One can fill several rows. It lists them all before anything is filled: what has its HSN missing (the item or the note), the suggested HSN, how many rows, and every invoice it goes on. Those with the same HSN for the same reason are together, under a status such as **Use 640299** or **Choose the HSN**. Resting the mouse on it, or clicking it, says why the HSN is missing, where the suggestion comes from, and what to do.
  - They all start **unticked**, and the client ticks the ones that are right. Each heading also has a tick for its whole group, which ticks or clears every suggestion under it.
  - Those of "Choose the HSN" are there too, with a dropdown. Picking an HSN ticks that one, so the heading has no tick for the group.
  - A counter at the top says how many rows it fills, such as **Fills 12 rows**, and changes with each tick. **Fill** is at the end. If items are ticked, it first reminds the client that their HSNs are saved in the master and used every month, and where to correct a mistake. Then **Fill and save to the master** fills them. **Undo** takes it back in one go.

### After the client answers
1. An answer for an **item** fills every blank line of that item, in the whole claim, and is saved in the outward master.
2. An answer for a document **without register lines** fills only that document. There's no item to save it for.
3. A cell the client typed is never changed.

**Errors:** HSN missing, Choose the HSN, HSN invalid

---

## Step 7. Make the rows

**When an invoice is split:** if its lines have a different HSN **or** a different tax rate.

| HSN | Tax rate | Result |
|---|---|---|
| Same | Same | One row, with the amounts added together |
| Different | Same | Split |
| Same | Different | Split |
| Different | Different | Split |

**Rules**
1. Lines with the same HSN and tax rate become one row. Two lines with a blank HSN are joined only if they're the same item.
2. If a tax rate has **one** HSN, its row takes GSTR-1's amounts as they are.
3. If a tax rate has **several** HSNs, each row takes its taxable value from the register. Its tax is value × rate, under GSTR-1's head.
4. The rows of each rate must equal GSTR-1, to the paisa. A difference of up to ₹1 goes on the largest row. If two are equally large, on the first.
5. Type, document type, number and date are the same on every row of a document.
6. If a rate with several HSNs has cess, it's left blank, and the client types it on the right row.
7. A credit or debit note, or an invoice only in GSTR-1, starts with one row for each tax rate. If it has several HSNs, the client adds a row for each, with [Add row](#adding-removing-and-leaving-out).

**Example**

GSTR-1:

| Tax rate | Taxable value | CGST | SGST |
|---|---|---|---|
| 12% | 3,000.00 | 180.00 | 180.00 |
| 18% | 1,500.00 | 135.00 | 135.00 |

Register:

| Item | HSN | Tax rate | Amount |
|---|---|---|---|
| Sandal A | 640299 | 12% | 1,000.00 |
| Sandal B | 640299 | 12% | 2,000.00 |
| Glue | 35069190 | 18% | 500.00 |
| Plastic sheet | 39201011 | 18% | 1,000.00 |

1A:

| HSN/SAC | Taxable Value | Tax Rate | Central Tax | State/UT Tax | Why |
|---|---|---|---|---|---|
| 640299 | 3,000.00 | 12 | 180.00 | 180.00 | One HSN at 12%, so GSTR-1's amounts |
| 35069190 | 500.00 | 18 | 45.00 | 45.00 | Two HSNs at 18%, so divided by the register |
| 39201011 | 1,000.00 | 18 | 90.00 | 90.00 | The same |

**Errors:** Cess missing

---

## Step 8. B2C-Small

GSTR-1 gives these only as totals, without invoice numbers. So they can't be matched one by one.

**Rules**
1. Take the sales register's lines that have no buyer GSTIN, are dated in the claim's months, and weren't used in [step 4](#step-4-match-with-the-register).
2. Get their HSNs as in [step 6](#step-6-get-the-hsn).
3. Add up by HSN and tax rate. Each is one row, for the whole claim, not for each month. The utility refuses the same HSN and rate twice here.
4. Compare each rate's taxable value with GSTR-1's. Up to ₹1 goes on the largest row.
5. **Credit notes to such buyers** are already subtracted in GSTR-1's totals, but aren't in the sales register. So the rows are more than GSTR-1, and it's an error. If the rate has one HSN, **Use GSTR-1's amounts** corrects it in one click. If it has several, the client reduces the right row.
6. **Below zero:** if returns are more than sales, GSTR-1's total at a rate is minus. 1A doesn't take that, so it's an error, "Minus amount".
7. The number is `B2COTH`, the date `01-07-2017` and the document Invoice/Bill of Entry. The utility wants these, and they can't be edited.
8. Only these rows can have IGST and CGST + SGST together, as sales to other states and within the state are in one row.
9. Without a sales register, there's one row for each tax rate, with its HSN missing.

| HSN/SAC | Taxable Value | Tax Rate | Integrated Tax | Central Tax | State/UT Tax |
|---|---|---|---|---|---|
| 640299 | 50,000.00 | 12 | 1,200.00 | 2,400.00 | 2,400.00 |
| 35069190 | 8,000.00 | 18 | | 720.00 | 720.00 |

**Errors:** B2C-Small doesn't add up, Minus amount, HSN missing, Choose the HSN

---

## Step 9. Check

Every row is checked by the same rules that filled it, and by the utility's own rules. This changes nothing in the rows.

### Errors in each column

| 1A field | Error | When | Client does |
|---|---|---|---|
| **Type of Outward Supply** | Supply type missing | Blank | Picks it |
| **Type of Document** | Document type missing | Blank, or GSTR-1's note type is unclear | Picks it |
| **No.** | Number missing | Blank, or made only of 0, `/` and `-` | Types it |
| | Number too long | Over 16 characters | Corrects it |
| | Symbol in the number | Has anything except letters, digits, `/` and `-` | Corrects it |
| **Date** | Date missing, Date invalid | Blank, or not a real date | Types it |
| | Date before GST | Before 01-07-2017 | Corrects it, or leaves the invoice out |
| | Date in the future | After today | Corrects it |
| | Date after the claim | After the To month. Before the From month is allowed | Corrects it, or leaves the invoice out |
| **HSN/SAC** | HSN missing | Not found in [step 6](#step-6-get-the-hsn) | Clicks the suggestion, or types it |
| | Choose the HSN | More than one is possible | Picks one, or types another |
| | HSN invalid | Not 4, 6 or 8 digits | Corrects it |
| **Taxable Value** | Value missing | Blank | Types it |
| | Tax is more than value | IGST + CGST + SGST is more than the value | Corrects it |
| **Tax Rate** | Rate missing | Blank | Types it |
| | Rate unclear | [Step 5](#step-5-compare-the-amounts), number 5 | Picks one of GSTR-1's rates for the row |
| **Integrated Tax** | IGST with CGST or SGST | Both are filled, except on B2C-Small | Clears the wrong one |
| | Only IGST on B2C-Large | A B2C-Large row has CGST or SGST | Clears them |
| | Tax missing | IGST, CGST and SGST are all blank | Types it, or leaves the invoice out |
| | Tax doesn't match rate | Isn't value × rate, by more than ₹1 | Corrects the HSN's share, the rate or the tax |
| **Central Tax, State/UT Tax** | Tax missing | Only one is filled | Types the other |
| | CGST and SGST differ | By more than ₹1 | Corrects them |
| | Tax doesn't match rate | Isn't value × rate, by more than ₹1 | Corrects it |
| **Cess** | Cess missing | The rate is split, and GSTR-1 has cess | Types it on the right row |
| **Any amount** | Amount invalid, Amount too long, Minus amount | Not a number, over 15 digits, or minus | Corrects it |

The rate isn't compared with the [GST list](GST_list.md), as it's the one already filed in GSTR-1.

### Errors in the whole document and across rows

| Error | When | Client does |
|---|---|---|
| Doesn't add up to GSTR-1 | The rows' value or taxes differ from GSTR-1 by more than ₹1, from the register or after an edit | Corrects the rows, or uses GSTR-1's amounts if there's only one row |
| B2C-Small doesn't add up | A rate's rows differ from GSTR-1's total by more than ₹1 | Uses GSTR-1's amounts if the rate has one HSN. Otherwise corrects the rows |
| Minus amount, on B2C-Small | GSTR-1's own total at that rate is minus | Leaves that row out |
| Same invoice twice | The same document type, number and financial year comes twice, or is in another claim and wasn't left out there | Leaves one out, or corrects the number |
| Same note number | A credit note and a debit note have the same number in one financial year | Corrects one, or leaves one out |
| Not in GSTR-1 | The type and number of a row aren't of any document in GSTR-1 | Corrects them, or removes the row |
| Duplicate row | Two rows of one document still have the same HSN and rate. Shouldn't happen; checked for safety | Removes one |

An error between two documents shows on **both**.

### The utility's rules

| The utility's rule | Where it's followed |
|---|---|
| All fields except cess are needed, and amounts can't be minus | Steps 2 and 3, and the table above |
| IGST, or both CGST and SGST. Only B2C-Small can have all three | Steps 3 and 8 |
| The tax can't be more than the value | The table above |
| No date after the To month | Steps 1 and 9 |
| The same document type, number, year, HSN and rate can't come twice | Steps 7 and 8 |
| All rows of one document have the same date and the same type | Step 7 |
| A credit note and a debit note can't share a number in one year | Step 3 |
| Credit notes are subtracted in the totals | Step 11 |
| All B2C-Small rows are in one JSON file | Step 11 |

The utility doesn't check that the tax is value × rate. That check is the tool's own, as on the inward side.

### Notes

| Note | When | The client can |
|---|---|---|
| Close match | The register has the number written in another way | Remove the match, if it's another bill |
| Repeat removed | The invoice is in the register more than once, with every line repeated | Do nothing |
| GSTR-1's tax used | The register has another rate or tax | Do nothing |
| Buyer's GSTIN differs | The number agrees, but the register has another GSTIN, or none | Do nothing |
| Changed from GSTR-1 | The client changed the type, number or date | Put GSTR-1's details back |

---

## Step 10. Review

**Screen:** [Review](tool_order.md#screen-4-review), the same one as inward. A switch at the top, **Inward** and **Outward**, changes the sheet, and shows how many errors each has.

- The outward sheet has the 12 cells of [What 1A needs](#what-1a-needs), with the same names and order, and **Status** after Sr. No.
- Filters, the status filter, [changed rows staying](tool_order.md#changed-rows), [**Leave out all**](tool_order.md#leave-out-all), search, **Flagged**, **Recheck** and **Undo** work as on the inward sheet, each for the side that's open.
- **Flagged** shows Status, No., HSN/SAC and Taxable Value, and the columns with an error.
- Clicking a status shows what it means and what to do. For an HSN, it also gives what the client needs to answer: the item's name, or the buyer for a note. GSTR-1 has only the buyer's GSTIN, so the name comes from the sales register, if that buyer is in it.
- **Suggestions** is there as long as any suggestion is open, or any HSN can be picked from a list.

### Editing

| When the client changes | Then |
|---|---|
| Type, document type, number or date | Every row of that document changes, with the note "Changed from GSTR-1" |
| The HSN of an item that was asked | Every blank line of that item is filled, and it's saved in the outward master |
| The HSN of any other row | Only that row changes, and nothing is saved |
| Value or rate | The tax is calculated again |
| Tax | If it no longer fits the rate, a [small pop-up](tool_order.md#value-rate-and-tax-together) suggests the rate that fits. Only if the row then equals GSTR-1 |
| Value, rate, tax or cess | The document must still equal GSTR-1, within ₹1. If not: "Doesn't add up to GSTR-1" |
| Anything that makes two rows the same (HSN and rate) | They're joined into one |

GSTR-1's own values are always kept, for matching and for the export summary.

### Adding, removing and leaving out
1. **Add row** opens a pop-up. The client types the document's number and type, then the HSN, rate and taxable value. The tool works out the taxes under GSTR-1's head.
2. It's refused until it's right, and so is a document that isn't in GSTR-1. "Not in GSTR-1" comes only there.
3. **Remove this row** is for a row added by hand, or if the document has other rows and doesn't add up.
4. **Leave out invoice** takes out the whole document. **Bring back invoice** returns it. B2C-Small has no invoices, so each of its rows is left out alone, and **Leave out all** doesn't count them.

### What is saved
Only after the recheck, when the HSN has no error: the item and its HSN, in the client's [outward master](#client-box-outward-master).

### After every change
The rules run again at once on that document, on any document it clashes with, and on every row the answer filled. The whole claim is checked when the review opens, if anything has changed since the last check, and always once more before the export.

---

## Step 11. Export

**Screen:** [Export](tool_order.md#screen-5-export). One JSON has both sides: first inward, then outward.

**Rules**
1. All the rules run once more, on both sides.
2. The summary shows each side's totals. Invoices and debit notes are added, and credit notes subtracted.
3. The outward totals must equal GSTR-1, less what was left out. Any difference is explained by an amount the client corrected.
4. Above 9,991 rows, counting both sides, it's split into several files. Each document stays in one file, and all B2C-Small rows are in one file.
5. The reversals go only in the last file, as now.

| # | Message | When | Client does |
|---|---|---|---|
| 1 | Errors still open | Either side has an error. Export still opens, but **Create JSON** is off | Clicks **Correct 3 rows**, which opens Review with only those rows |
| 2 | Nothing to export | Every document of a side was left out, or there are none | Goes back to Review or Upload |
| 3 | Reversals missing | As on the inward side | Types them |

**Summary of the outward side (only to read):**
- Totals in 1A and in GSTR-1
- Documents left out by the client
- In the register but not in GSTR-1
- Documents corrected or added by GSTR-1A
- Close matches, with both numbers
- Invoices entered more than once in the register and used once
- GSTR-1's tax used, with the register's rate and tax
- Buyers' GSTINs that differ
- HSNs typed, picked or confirmed by the client
- Values changed from GSTR-1, with the old and new value
- Documents only at 0%, which aren't in 1A
- Other GSTR-1 tables, which aren't used, with how many documents and their value
- GSTR-1 dates the register doesn't cover
- Unreadable cells counted as blank

---

## What the client reads

Wording that's the same as on the inward side is in [tool_order.md](tool_order.md#what-the-client-reads): number, date, value, tax, cess, amount and duplicate row errors. Only what's new or different is here. Figures are examples.

### In the review

| Name | What it means | What to do |
|---|---|---|
| Supply type missing | 1A needs to know who this was sold to, and this cell is blank. | Pick B2B if the buyer has a GSTIN. If not, pick B2C-Large |
| HSN missing | The register has no HSN for Sandal A. | Type it. It's filled on all 12 lines of this item. With a suggestion: Click Use 640299 if it's right. Every other GENTS item at 12% has it |
| HSN missing, on a note | GSTR-1 doesn't give the HSN of a credit note. | Type it from the note. With a suggestion: Click Use 640299 if it's right. It's the only HSN this buyer bought at 12% |
| Choose the HSN | Sandal A has 2 HSNs in the register. Or: This buyer bought items with 3 HSNs at 18%. | Pick the right one, or type another |
| Rate unclear | GSTR-1 has this invoice at 12% and 18%. The register's amounts don't fit them. | Pick the rate of this row from the bill |
| Only IGST on B2C-Large | B2C-Large is a sale to another state, so it has only IGST. | Clear CGST and SGST |
| Doesn't add up to GSTR-1 | The rows of this invoice add up to 50,000.00. GSTR-1 has 50,200.00. So the value is 200.00 less. | Correct the rows from the bill. With one row: Click Use GSTR-1's amounts |
| B2C-Small doesn't add up | At 12%, the rows add up to 48,000.00. GSTR-1 has 50,000.00. So the value is 2,000.00 less. | With one HSN: Click Use GSTR-1's amounts. With several: Reduce the row of the item that was returned, or add the missing sales register |
| Minus amount, on B2C-Small | At 12%, returns were more than sales, so GSTR-1's total is -2,000.00. 1A doesn't take minus amounts. | Leave this row out |
| Same invoice twice | The same invoice number is also in row 40. Or: The same invoice number is also in the February 2025 claim. | Leave one of them out. Or: Leave this one out |
| Same note number | This credit note has the same number as the debit note in row 40. | Correct the number that's wrong, or leave one of them out |
| Not in GSTR-1 | Only invoices in GSTR-1 go into 1A. The one uploaded for this claim has none with this number. | Correct the number, or remove the row |

| Note | What it means | What to do |
|---|---|---|
| Close match | GSTR-1 has this invoice as SF/007/24-25. The register has SF-7-24-25, with the same buyer and amounts. | If they're two different bills, click Remove the match. If not, do nothing |
| Repeat removed | The register has this invoice 2 times, with the same items each time. They add up to 1,00,000.00, and GSTR-1 has 50,000.00, so the tool used it once. | Nothing to do here. Remove the extra entry from your books |
| GSTR-1's tax used | The register has this invoice at 18%. GSTR-1 has 5%. 1A must match GSTR-1, so the tool used 5%. | Nothing to do here. Check the rate in your books |
| Buyer's GSTIN differs | The register has another GSTIN for this buyer than GSTR-1. 1A doesn't need it. | Nothing to do here. Correct it in your books |
| Changed from GSTR-1 | Date is 04-03-2025 in GSTR-1, and was changed here to 05-03-2025. | If that's right, do nothing. If not, click Put GSTR-1's details back |

### On the other screens

| Screen | Name | Line |
|---|---|---|
| Outward master | Item missing | Type the item's name |
| Outward master | HSN missing, HSN invalid | Type 4, 6 or 8 digits |
| Outward master | Already in the list | Change the HSN in that row instead |
| New claim | Can't read the file | Upload the GSTR-1 as downloaded from the portal |
| New claim | Not a GSTR-1 | Upload the GSTR-1 as downloaded from the portal |
| New claim | GSTR-1 missing | Upload the GSTR-1 of March 2025 |
| New claim | Not filed yet | File this GSTR-1 on the portal, then upload it again |
| New claim | Uploaded twice | Remove one of the March 2025 files |
| New claim | Another GSTIN | Upload this client's GSTR-1. This one is for 29AAAAA0002A1Z5 |
| New claim | Wrong month | Upload the right GSTR-1. This one has a bill of 05-04-2025 |
| New claim | Client not ticked | Tick it, or remove the registers |
| Review, Add row | Not in GSTR-1 | Correct the number |
| Export | Errors still open | Correct 3 rows in Review |
| Export | Nothing to export | Every outward invoice was left out. If there were none: GSTR-1 has no invoices |

---

## Still open

- **Amendments,** which correct an earlier month's document: only listed for now. To be decided together with 2B's amendments.
- **GSTR-1A:** a sample file is needed before it's built. What these rules say about it is settled.
