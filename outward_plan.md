# Plan: building the outward side

How, and in what order, the outward side of 1A is built. **All its steps are built,** except the GSTR-1A, which waits for a sample file. What's left to check is in [section 7](#7-when-outward-is-finished).

It continues [plan.md](plan.md), which built the inward side in steps 1 to 21, stages A to G. This one has steps 22 to 41, stages H to N.

| Rules used | For |
|---|---|
| [outward_tool_order.md](outward_tool_order.md) | Every outward rule and error, and its wording |
| [tool_order.md](tool_order.md) | What's the same on both sides: screens, editing, saving, export |
| [setup_rules.md](setup_rules.md) | Clients, months and files |

The rules stay in those files. If this plan and a rule file differ, the rule file is right.

- [1. What is covered](#1-what-is-covered)
- [2. How it will be built](#2-how-it-will-be-built)
- [3. Questions to settle](#3-questions-to-settle)
- [4. The steps](#4-the-steps)
- [5. The JSON, field by field](#5-the-json-field-by-field)
- [6. Where each rule is built](#6-where-each-rule-is-built)
- [7. When outward is finished](#7-when-outward-is-finished)

---

## 1. What is covered

| In this plan | Later |
|---|---|
| GSTR-1: B2B, B2C-Large, B2C-Small, and credit and debit notes | Amendments and other tables (only counted and listed) |
| GSTR-1A, once there's a sample | – |
| Sales register from Tally | Registers from other software, and credit and debit note registers |
| The client's outward master | – |
| The outward sheet in Review, and its part of Export and the JSON | 3B, reversals and net ITC |
| Monthly filers | Quarterly filers |

---

## 2. How it will be built

The [ways of working](plan.md#ways-of-working) and [what it's built with](plan.md#what-its-built-with) stay as they are: one step at a time, tests first, each rule in one place, no guessing, and only made-up files on GitHub.

### Folders

Inward and outward never use each other. What both need is written once, in a shared folder.

| Folder in `backend/app` | Now | With outward |
|---|---|---|
| `core` | Basic checks | The same. Two new kinds of file |
| `lists` | GST rates and 17(5) HSNs | The same |
| `readers` | 2B, purchase register, master | Also GSTR-1. The register reader also reads the sales register |
| `storage` | Saved data | Also the outward tables |
| `setup` | Clients, client box, new claim | Also the outward master and the new files |
| **`review`** (new) | – | What both review sheets share: errors and notes on a row, filters and counts, Undo |
| `inward` | Inward rules and its review | Only inward's own rules. **No rule changes** |
| **`outward`** (new) | – | Outward's own rules and its review |
| `export` | Inward summary and JSON | Both sides |
| `web` | Link to the screens | Also outward's sheet |

**Which folder may use which:** `review` uses `core`, `storage` and `setup`. `inward` and `outward` use `review`, and never each other.

### Files in `outward`

One file for each step, named as on the inward side:

| File | Its job | Rules |
|---|---|---|
| `from_gstr1.py` | Documents from GSTR-1 | [Step 3](outward_tool_order.md#step-3-fill-from-gstr-1) |
| `matching.py` | Exact and close match | [Step 4](outward_tool_order.md#step-4-match-with-the-register) |
| `totals.py` | Comparing the amounts | [Step 5](outward_tool_order.md#step-5-compare-the-amounts) |
| `hsn.py` | HSN and suggestions | [Step 6](outward_tool_order.md#step-6-get-the-hsn) |
| `rows.py` | Joining and splitting | [Step 7](outward_tool_order.md#step-7-make-the-rows) |
| `b2c_small.py` | B2C-Small | [Step 8](outward_tool_order.md#step-8-b2c-small) |
| `fill.py` | Runs the files above in order | – |
| `claim.py` | The only one that reads or saves anything | – |
| `review/` | Checks, edits and the sheet | [Steps 9 and 10](outward_tool_order.md#step-9-check) |

---

## 3. Questions to settle

Only two are left, and neither holds up the building.

| # | Question | Suggestion | Needed by |
|---|---|---|---|
| 1 | **GSTR-1A:** what does its file look like? There's no sample yet | You send one, if any client has filed it. The rest is built without waiting | The end of step 24 |
| 2 | **Amendments:** how do corrections to an earlier month's document go into 1A? | Only listed for now. Decide them together with 2B's amendments | After step 41 |

**To confirm on the portal** (these don't hold up the building):
- Whether the limit of rows in a file counts both sides together. Until then it does, which is the safe way.

**Settled**
- **Base:** GSTR-1. The sales register is mainly for the HSN.
- **Exact match:** invoice number and financial year. The buyer's GSTIN isn't in the key.
- **Close match:** similar number, financial year, buyer's GSTIN, and amounts within ₹1.
- **Split:** if the HSN **or** the tax rate is different.
- **Saved HSN:** for the item, never for the stock group. The stock group only gives a suggestion.
- **Credit and debit notes:** from GSTR-1. There's no register for them: the client enters their HSN by hand, with a suggestion from that buyer's sales.
- **GSTR-1A:** an optional upload. Its corrected documents replace those in GSTR-1, and missed ones are added.
- **A GSTR-1 that isn't filed:** refused.
- **Reverse charge sales, and the 0% part of an invoice:** not filled, only listed.
- **Other GSTR-1 tables:** not filled, only listed.
- **An invoice entered twice in the register:** if every line is repeated exactly, it's used once, with a note.
- **Suggestions:** one click for each, or the **Suggestions** list for all.
- **B2C-Small below zero:** an error.
- **The portal's ZIP:** taken as it is.

---

## 4. The steps

| Stage | Steps | At the end you can see |
|---|---|---|
| **H. Getting ready** | 22 and 23 | The inward side working exactly as before |
| **I. Reading** | 24 and 25 | GSTR-1 and the sales register read correctly, with counts and totals |
| **J. Setup** | 26 to 28 | The new files on New claim, and the outward master |
| **K. Filling** | 29 to 34 | The outward side filled from real files |
| **L. Review** | 35 to 37 | Every error and note, and correcting them |
| **M. Export** | 38 and 39 | One summary and one JSON for both sides |
| **N. Screens and final test** | 40 and 41 | The whole tool, with both sides |

You see the result after each stage, before the next one starts.

---

### Stage H. Getting ready

#### Step 22. Share what both sides need
**Do**
1. Make the `review` folder. Move into it, from `inward/review`, what isn't about inward: the errors and notes on a row, the filters and counts, saving a change, and Undo.
2. Move the shared amounts of an invoice (value and taxes) out of `inward` too.
3. Keep every inward rule, name and wording as it is.
4. Keep the saved data as it is, so claims already made still open.

**Must pass**
- All inward tests pass without changing what any of them expects.
- The March and November 1A, filled before and after, are the same in every cell.
- No file in `inward` uses `outward`, or the other way round. A test checks this.

#### Step 23. Made-up files
**Do**
1. Add to the maker of test files: a GSTR-1 JSON, alone and in a ZIP, and a sales register, in the same layout as the real ones.
2. Use made-up buyers, valid GSTINs and made-up items.
3. Include the cases the real files don't have: B2C-Large, B2C-Small, exports, SEZ, reverse charge, an invoice with a 0% item, amendments and cess.

**Must pass**
- The made-up GSTR-1 has the same field names and kinds of values as the real one.
- The made-up sales register adds up to the made-up GSTR-1.

---

### Stage I. Reading the files

#### Step 24. Read GSTR-1
**Rules:** [Step 2](outward_tool_order.md#step-2-read-and-clean), [Step 3](outward_tool_order.md#step-3-fill-from-gstr-1)

**What the real file showed**
- The client's GSTIN and the month are at the top, and so is the filing date.
- Invoices are grouped by buyer. The buyer's GSTIN is given once for each group, without a name.
- Each invoice has one line for each tax rate, with its value and taxes.
- CGST, SGST or cess can be there as 0, or not be there at all.
- Notes are in a table of their own, with the letter C or D, and without the number of their invoice.
- There's an HSN summary, but only as totals. It can't say which invoice has which HSN, so it doesn't fill anything. It's only compared with 1A, in the [HSN check](tool_order.md#hsn-check).

**Names in the file**

| In the file | Holds | Used for |
|---|---|---|
| `gstin`, `fp`, `fil_dt` | Client's GSTIN, month (mmyyyy), filing date | File errors |
| `b2b` | Invoices to buyers with a GSTIN (`ctin`) | B2B |
| `cdnr` | Notes to them | B2B notes |
| `b2cl` | Large invoices without a GSTIN | B2C-Large |
| `cdnur` | Notes without a GSTIN. Only those on large B2C invoices are used | B2C-Large notes |
| `b2cs` | Other sales without a GSTIN, as totals | B2C-Small |
| `inum`, `idt`, `inv_typ`, `rchrg` | Number, date, type (R is Regular), reverse charge | Each invoice |
| `nt_num`, `nt_dt`, `ntty` | Number, date, C or D | Each note |
| `txval`, `rt`, `iamt`, `camt`, `samt`, `csamt` | Value, rate, IGST, CGST, SGST, cess | Each line |

Only `b2b`, `cdnr` and the HSN summary were in the real file. The others are from the portal's layout, and are checked again when a real file has them.

**Do**
1. Read the JSON with exact amounts. If it's damaged, give "Can't read the file".
2. If it's a ZIP, open it and read the GSTR-1 JSONs inside. Limit its size once opened, so a harmful ZIP can't fill the disk.
3. If it isn't a GSTR-1, give "Not a GSTR-1". If it has no filing date, give "Not filed yet".
4. Take the month and GSTIN from inside the file.
5. Read each document with its lines, and remember its table.
6. Count the documents, and add up the value, of every other table.
7. For amendments, also note which original documents they correct.
8. List every value that couldn't be read.
9. **GSTR-1A,** once there's a sample: read it the same way, and tell it from a GSTR-1 by what's inside.

**Must pass**
- The number of documents, and the total of each amount, equal the file's own.
- A missing tax and a tax of 0 give the same result.
- An SEZ invoice inside the B2B table is counted under SEZ, not filled.
- A table the tool doesn't know is listed, and doesn't stop anything.
- A 2B or 3B JSON is refused, and so is a GSTR-1 without a filing date.
- The same GSTR-1, alone or in the portal's ZIP, gives the same result.

#### Step 25. Read the sales register
**Rules:** [Step 2](outward_tool_order.md#step-2-read-and-clean)

**What the real file showed**
- The columns are the same as in the purchase register. Only the title in the first row, and the sheet's name, say that it's a sales register.
- The client's own invoice number is in **Voucher No**. Inv/Ref No is blank on every line.
- Every line has the buyer's GSTIN.
- Some lines have a blank HSN.
- One Stock Group, "Primary", had a hidden character before it.

**Do**
1. Tell the kind of register from its title, then from the sheet's name. If neither says it, use the place it was uploaded in.
2. Use the same reader for both registers. For sales, take the number from Voucher No and the date from Voucher Date.
3. Group the lines by number and financial year.
4. Compare item and stock group names without capitals, extra spaces and hidden characters.
5. Keep the lines without a buyer GSTIN, for B2C-Small.
6. Make a fingerprint of each file, so the same one is caught even with a new name.

**Must pass**
- The lines add up to the register's own grand total.
- A purchase register is never taken as a sales register, or the other way round.
- The same number in two financial years gives two entries.
- Purchase registers are read exactly as before.

---

### Stage J. Setup

#### Step 26. Saved data
**Do**
1. Make these tables:

| Table | Holds |
|---|---|
| GSTR-1 documents | Form (GSTR-1 or GSTR-1A), table, type, buyer's GSTIN, number, date. As read, never changed |
| GSTR-1 lines | Each document's value and taxes for each rate. As read, never changed |
| GSTR-1 B2C-Small totals | Month, rate, value and taxes. As read, never changed |
| Register items | The table there is now, also for the sales register |
| Items | Client, item, HSN, first found in |
| 1A outward documents | What each document has once: type, number and date, the match, and the client's choices |
| 1A outward rows | HSN, rate, value, taxes and cess, and where each came from |
| Changes | The table there is now. Each change also says which side it was on |

2. For every filled cell, save its source: GSTR-1, register, saved answer, calculated or typed.
3. Removing a client, or a draft, also removes its outward data.
4. **Claims made before this:**
   - Exported and filed ones stay as they are.
   - A draft needs its GSTR-1 before it can go on. What was corrected on its inward side stays.

**Must pass**
- An older backup is brought up to date without losing anything.
- Changing the outward master doesn't change an exported claim.
- One client's data never appears in another's.

#### Step 27. Outward master
**Rules:** [Client box: Outward master](outward_tool_order.md#client-box-outward-master)

**Do**
1. Show, add, change and remove items, with the 4 errors.
2. Keep each item once, whatever its capitals and spaces.
3. Remember the claim it was first found in.

**Must pass**
- Every error has a test that causes it, and one that just avoids it.
- "Sandal A" and "sandal  a" are one item.

#### Step 28. Upload
**Rules:** [Step 1](outward_tool_order.md#step-1-upload)

**Do**
1. Take in GSTR-1, GSTR-1A and the sales register, tell their kind, and check every error of step 1.
2. Let the 2Bs and GSTR-1s give the months together, if the client picked none.
3. Ask one tick for both registers.
4. If a file changes after filling, fill again, and keep the client's own changes on documents that are still there. Changing a GSTR-1 doesn't touch the inward side.

**Must pass**
- Files of both sides, dropped together in any order, each go to the right place.
- A month with a 2B but no GSTR-1 gives "GSTR-1 missing".
- No register and no GSTR-1A is allowed.
- Replacing a sales register keeps every HSN the client typed.

---

### Stage K. Filling 1A

#### Step 29. Fill from GSTR-1
**Rules:** [Step 3](outward_tool_order.md#step-3-fill-from-gstr-1)

**Do**
1. Make one document for each invoice and note, with one line for each tax rate.
2. Fill type, document type, number and date.
3. Make credit note amounts plus.
4. If a tax is 0, leave it blank.
5. Put aside what's only listed: other tables, reverse charge sales, and the 0% part of an invoice.
6. If there's a GSTR-1A, use its document instead of the same one in GSTR-1, and add those missed there. Keep GSTR-1's own values for the summary.

**Must pass**
- Filled documents, and those only listed, add up to everything in the file.
- A credit note becomes "Credit Note" with plus amounts.
- B2C-Large never has CGST or SGST.
- An invoice with items at 12% and 0% → only the 12% part is filled, and the rest is listed.
- An invoice of 10,000 in GSTR-1 and 12,000 in GSTR-1A → 12,000, once.

#### Step 30. Match with the register
**Rules:** [Step 4](outward_tool_order.md#step-4-match-with-the-register)

**Do,** in two rounds over all invoices. Credit and debit notes are left out of it:
1. **Exact:** same number and financial year.
2. **Close:** the number differs only in symbols, spaces, capitals or front zeros, **and** the buyer's GSTIN and amounts agree. Only if there's one such entry for the invoice, and one such invoice for the entry.

Then:

3. Use each entry only once.
4. Keep the kind of match, the register's number and its GSTIN, for the notes.
5. Keep the entries that weren't used, for step 34 and the export summary.
6. List the GSTR-1 dates that no register covers.

**Must pass**
- An exact match with another buyer GSTIN is still a match, with its note.
- Two possible close matches → no match.
- A similar number with another buyer, or with amounts ₹1.01 apart → no match.
- A credit note with the same number as an invoice doesn't take its entry.
- Uploading the registers in another order gives the same matches.

#### Step 31. Compare the amounts
**Rules:** [Step 5](outward_tool_order.md#step-5-compare-the-amounts)

**Do,** for each matched invoice, in this order:
1. The register is 2, 3 or more times GSTR-1, and every line is repeated exactly → use the lines once, and keep it for the note. The same rule as inward's, from one shared place.
2. The value differs by more than ₹1 in any other way → mark "Doesn't add up to GSTR-1".
3. GSTR-1 has one rate → use it for every line. If the register's rate or tax was different, keep it for the note.
4. GSTR-1 has several rates → add up the lines of each rate. Those that agree keep their rate. The others get a blank rate, marked "Rate unclear", with GSTR-1's rates as choices.

**Must pass**
- 3,000 at 5% in GSTR-1 and 18% in the register → 5%, with a note.
- 10,000 at 12% and 5,000 at 18%, against one line of 15,000 at 18% → "Rate unclear".
- IGST in GSTR-1 but CGST and SGST in the register → 1A shows IGST.
- A difference of 1.00 passes. 1.01 doesn't.
- 10,000 at 12% and 2,000 at 0%, the same in both files → only the 12% row, and no error.
- Two equal lines that add up to GSTR-1 → both are kept.
- Lines of 30,000 and 20,000, each entered twice, with 50,000 in GSTR-1 → used once, with a note.
- 2 times, but one line isn't repeated → "Doesn't add up to GSTR-1".

#### Step 32. Get the HSN
**Rules:** [Step 6](outward_tool_order.md#step-6-get-the-hsn)

**Do**
1. Look in this order: the line, the outward master, the same item in any sales register of this client.
2. If the same item has several HSNs, leave it blank and keep them as choices.
3. Work out the suggestion, from the stock group or from the buyer, at the same tax rate.
4. Never fill a suggestion.

**Must pass**
- A blank line whose item has 640299 on another invoice → 640299.
- An item with an answer in the outward master → that answer, even if another line has another HSN.
- A group where every other item at that rate has one HSN → a suggestion. With two HSNs → none.
- An item under "Primary" → no suggestion.
- A credit note to a buyer with one HSN at 12% → a suggestion. With three HSNs → "Choose the HSN", with three choices.
- "BOX" counts as blank.
- Nothing suggested is ever Ready before the client clicks it.

#### Step 33. Make the rows
**Rules:** [Step 7](outward_tool_order.md#step-7-make-the-rows)

**Do**
1. Join the lines with the same HSN and rate. Those with a blank HSN only if they're the same item.
2. **One HSN at a rate:** GSTR-1's amounts as they are.
3. **Several HSNs at a rate:** the register's value, and the tax as value × rate under GSTR-1's head. The small difference goes on the largest row.
4. **Not in a register:** one row for each rate of GSTR-1, with a blank HSN.
5. **Cess:** from GSTR-1. If the rate is split, blank, for the client to type.

**Must pass**
- After rounding, the rows of each rate equal GSTR-1 to the paisa, and each row's tax still fits its rate within ₹1.
- The four cases of same or different HSN and rate give one row, or two, as in the rules.
- The example in the rules gives exactly its three rows.

#### Step 34. B2C-Small
**Rules:** [Step 8](outward_tool_order.md#step-8-b2c-small)

**Do**
1. Take the lines without a buyer GSTIN that step 30 didn't use, and that are dated in the claim's months.
2. Add up by HSN and rate, for the whole claim.
3. Compare each rate with GSTR-1, and put the small difference on the largest row.
4. More than ₹1 → mark "B2C-Small doesn't add up". If the rate has one HSN, offer GSTR-1's amounts.
5. If GSTR-1's total at a rate is minus, mark "Minus amount".
6. Put `B2COTH` and `01-07-2017` on every row.

**Must pass**
- Two months with the same HSN and rate → one row.
- Sales within the state and to another state → one row, with all three taxes.
- A B2C-Large invoice is never counted here too.
- A GSTR-1 without B2C-Small, and no such lines → no row and no error.
- 50,000 in the register and 48,000 in GSTR-1, after a return, with one HSN → an error, cleared by one click.
- A total of -2,000 in GSTR-1 → "Minus amount".

**End of stage K: first real test.** March 2025 is filled from the real GSTR-1 and sales register:
- Every document of GSTR-1 is in 1A, or on the list of those not filled.
- The value and each tax equal GSTR-1 to the paisa.
- Every blank HSN is either in the register as blank, or belongs to a note.
- It's compared with the client's own 1A, and every difference is explained.

---

### Stage L. Review

#### Step 35. Check everything
**Rules:** [Step 9](outward_tool_order.md#step-9-check), [What the client reads](outward_tool_order.md#what-the-client-reads)

**Do**
1. **Check each cell,** in the order of the 1A columns, with every error in the table of step 9.
2. **Check each document:** Doesn't add up to GSTR-1. Not in GSTR-1. Duplicate row.
3. **Check B2C-Small** against GSTR-1's totals.
4. **Check between documents:** Same invoice twice. Same note number. Shown on both. Also look in this client's other claims, and name that claim.
5. **Add the notes:** Close match. Repeat removed. GSTR-1's tax used. Buyer's GSTIN differs. Changed from GSTR-1.
6. **Hold back an error that depends on another.** With a blank rate, the tax isn't checked against it.
7. Give each error its real figures, and its choices or suggestion.
8. Count All, Errors and Ready, and the rows with each status.

**Must pass**
- Every error and note has one test that causes it, one that just avoids it, and one on its exact wording.
- Nothing blank is ever Ready, except a tax that doesn't apply, or cess.
- Every Ready row also passes the utility's own checks (step 39).

#### Step 36. Editing
**Rules:** [Step 10](outward_tool_order.md#step-10-review)

**Do**
1. **Change a cell.** Type, document type, number and date change on every row of the document. Others change only that row.
2. **Use a suggestion,** or pick one of the choices, with one click. **Suggestions** lists every open one, and fills those ticked, as one change.
3. **Add, remove and join** rows, **leave out** and bring back documents, as on the inward side.
4. **Choices:** use GSTR-1's amounts, put GSTR-1's details back, remove a close match.
5. **Undo** any change of this side, one at a time, back to the start.
6. **Recheck** that document, any it clashes with, and every row the answer filled. Not the whole sheet.
7. The **Recheck** button also fills what the outward master has by now.

**Must pass**
- An invoice of 15,000 is split by hand into 10,000 and 5,000 with two HSNs. It equals GSTR-1 and turns Ready.
- A row for a document that isn't in GSTR-1 is refused.
- B2C-Small's number and date can't be changed.
- Suggestions never fills "Choose the HSN" unless the client picks one, and one Undo takes back all it filled.
- After any set of changes, undoing all of them gives back exactly the first sheet.
- An outward change never changes an inward row, or its Undo.

#### Step 37. Save the answers
**Rules:** [What is saved](outward_tool_order.md#what-is-saved)

**Do**
1. Save an item's HSN only when the recheck finds no error in it.
2. Fill every other blank line of that item, in the whole claim. Join the rows that become the same.
3. Never change a cell the client typed, or an HSN that came from the register.
4. For a document without register lines, fill only that document and save nothing.
5. Undoing a change also takes back what it saved and filled.

**Must pass**
- One answer clears "HSN missing" on every line of that item.
- Next month's claim uses it without asking.
- An answer on a credit note isn't saved in the outward master.

---

### Stage M. Export

#### Step 38. Summary
**Rules:** [Step 11](outward_tool_order.md#step-11-export)

**Do**
1. Run every rule once more on both sides. If anything is found, go back to Review.
2. Add up invoices and debit notes, and subtract credit notes.
3. Compare the totals with GSTR-1, less the documents left out.
4. Prepare every list of step 11.

**Must pass**
- An unchanged claim equals GSTR-1 to the paisa.
- Every change made by the tool or the client appears in one of the lists.
- Inward's summary is the same as before.

#### Step 39. JSON
**Rules:** [section 5](#5-the-json-field-by-field) of this plan, taken from the utility's own code

**Do**
1. Write inward's documents first, then outward's, and number them together from 1 in each file.
2. Split above 9,991 rows, counting both sides. Keep each document in one file, and all of B2C-Small in one file.
3. Read the finished file back, and compare it with both sheets.
4. Rewrite the utility's outward checks separately, only for testing. Every exported row must pass them.

**Must pass**
- For the same small set of rows, our JSON and the utility's own JSON are the same. *You'll need to run the utility once in Excel for this, as it can't run here.*
- B2C-Small is never divided between two files.
- The inward part is written exactly as before.

---

### Stage N. Screens and final test

#### Step 40. Screens
**Do**

| Screen | What's new |
|---|---|
| Client box | **Outward**, a second list under Master |
| New claim | A place for each month's GSTR-1 and GSTR-1A, and for the sales register |
| Review | A switch, **Inward** and **Outward**, with the errors of each. The outward sheet, its Add row pop-up, choices and suggestions, with the **Suggestions** list |
| Export | Outward's totals beside inward's, and its lists |
| Tour | A tip for each new button |

1. Use the same parts and look as now ([DESIGN.md](frontend/DESIGN.md)): rounded, minimal, and no explaining lines on the screens.
2. The screens have no rules of their own. Every error and its wording comes from the backend.
3. Work on large files in the background, and show progress.

**Must pass**
- A full claim, from adding a client to the JSON with both sides, runs by clicking through the screens in a real browser.
- Everything on the inward screens works as before.

#### Step 41. Final test
**Do**
1. **March 2025,** with the real files of both sides.
2. **Another month,** with real files not used while building. One with B2C sales, if there is one.
3. **Hard cases,** with made-up files: no register, several rates, several HSNs at one rate, B2C-Large, B2C-Small, cess on a split invoice, an invoice entered twice, two months, the same number in two years.
4. **Size:** 10,000 rows on each side, filled within a minute, and an edit rechecked within a second, with five people working at once.
5. **By hand:** 25 documents picked at random, checked by you against the bills.

**Finished when**
- Totals equal GSTR-1 in every month, with every difference explained.
- No wrong row is shown as Ready.

---

## 5. The JSON, field by field

Taken from the utility's own code. The top of the file is the same as in [plan.md](plan.md#5-the-json-field-by-field). Outward documents go in the same list, `stmt01A`, after the inward ones.

**Each document**

| JSON name | 1A field | Note |
|---|---|---|
| sno | Serial number | Text. Goes on from the last inward one |
| ostype | Type of Outward Supply | B2B, B2C-Large or B2C-Small |
| odtype | Type of Document | |
| oinum | No. | Capitals |
| oidt | Date | dd-mm-yyyy |
| ohsn | The document's rows | List |

**Each row of a document,** in the utility's order:

| JSON name | 1A field | Written as |
|---|---|---|
| hnum | HSN/SAC | Text |
| txRt | Tax Rate | Number |
| txVal | Taxable Value | Number |
| iamt | Integrated Tax | Number. 0 if blank |
| samt | State/UT Tax | Number. 0 if blank. Here it comes before Central Tax |
| camt | Central Tax | Number. 0 if blank |
| cess | Cess | Number. 0 if blank |

- All B2C-Small rows are one document, as they share their number and date.
- Credit note amounts stay plus. The document type shows that they're subtracted.

---

## 6. Where each rule is built

So nothing is missed. Each line is ticked when it's done.

| Rule file | Section | Step | Done |
|---|---|---|---|
| outward_tool_order.md | Client box: Outward master | 27, 37 | Yes |
| | Step 1. Upload | 24, 25, 28 | Yes, without GSTR-1A |
| | Step 2. Read and clean | 24, 25 | Yes |
| | Step 3. Fill from GSTR-1 | 24, 29, 35 | Yes |
| | Step 4. Match with the register | 30 | Yes |
| | Step 5. Compare the amounts | 31 | Yes |
| | Step 6. Get the HSN | 32 | Yes |
| | Step 7. Make the rows | 33 | Yes |
| | Step 8. B2C-Small | 34 | Yes |
| | Step 9. Check | 35 | Yes |
| | The utility's rules | 35, 39 | Yes |
| | Step 10. Review | 36, 37, 40 | Yes |
| | Step 11. Export | 38, 39, 40 | Yes, without GSTR-1A |
| | What the client reads | 27, 28, 35, 38 | Yes |

---

## 7. When outward is finished

| # | Needed | Done |
|---|---|---|
| 1 | The questions in section 3 are settled, except amendments | Yes |
| 2 | Every line in section 6 is ticked | Yes, without GSTR-1A |
| 3 | Every error and note has its tests, and all of them pass | Yes |
| 4 | March 2025 and one more month equal GSTR-1 | March 2025, yes. **You:** send one more month's files |
| 5 | Our JSON is the same as the utility's for the same rows. **You:** run the utility once in Excel | The text is the same, and the utility's own checks find nothing. Not yet run in Excel |
| 6 | The inward side gives the same result as before | Yes |
| 7 | The rule files and the code say the same thing | Yes |
| 8 | No client data is on GitHub | Yes |
| 9 | 25 documents are right. **You:** check them against the bills | No |

**After that:** 3B and the reversals, which are [built](tool_order.md#3b-check), sign-in and daily backups, also built, and [putting it online](README.md#put-it-online).
