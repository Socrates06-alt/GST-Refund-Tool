# Plan: building the backend, inward side

The tool will be a **web app**, used in the browser. The backend is the part that works behind the screens: it reads the files, fills 1A, checks it, saves the work and creates the JSON. The [screens](frontend/README.md) are built on it.

**All stages, A to G, are built.** What's left for you to check is in [section 7](#7-when-the-backend-is-finished).

| Rules used | For |
|---|---|
| [setup_rules.md](setup_rules.md) | Clients, months, files, master, 17(5) list |
| [tool_order.md](tool_order.md) | Order of work, every error and its wording, editing, saving, export |
| [inward.md](inward.md) | Each 1A column, and rules across rows |
| [GST_list.md](GST_list.md) | GST rates by date |
| [17(5)_list.md](17%285%29_list.md) | HSNs to ask about |

This plan says **how and in what order** to build. The rules stay in those files. If this plan and a rule file differ, the rule file is right.

- [1. What is covered](#1-what-is-covered)
- [2. How it will be built](#2-how-it-will-be-built)
- [3. Questions to settle](#3-questions-to-settle)
- [4. The steps](#4-the-steps)
- [5. The JSON, field by field](#5-the-json-field-by-field)
- [6. Where each rule is built](#6-where-each-rule-is-built)
- [7. When the backend is finished](#7-when-the-backend-is-finished)

---

## 1. What is covered

| In this plan | Later |
|---|---|
| 2B sheets B2B and B2B-CDNR | Other 2B sheets (only counted and listed), and invoice types other than Regular |
| Purchase register, master, 17(5) list | Outward and the sales register |
| The work behind all the screens. The screens themselves are [built too](frontend/README.md) | Sign-in and [what puts it online](README.md#put-it-online), built since |
| Inward part of the JSON | 3B, reversals and net ITC |
| Monthly filers | Quarterly filers |

**The JSON can't be filed yet.** The utility refuses it without the reversal amounts from 3B, and the refund also needs outward. This plan makes and tests the inward part, so the rest can be added without changing it.

---

## 2. How it will be built

### Ways of working
1. **One step at a time.** Each step is finished and tested before the next one starts.
2. **Tests come first.** For each rule, the examples and right answers are written before the code.
3. **Each rule is written in one place only.** The same rule fills the row, checks it, and rechecks it after an edit.
4. **No guessing.** If a rule is unclear, work stops there and you're asked. The rule file is updated first, then the code.
5. **2B's original values are never changed.** Edits are kept beside them.
6. **Amounts are exact to the paisa.** Ordinary computer arithmetic can be off by a tiny amount, so exact decimal numbers are used.
7. **The same files always give the same result,** whatever order they're uploaded in.
8. **Client data stays private.** Only made-up files go to GitHub. Real files are used for testing outside it. Online, nothing can be opened without signing in.

### What it's built with

| Need | Choice | Why |
|---|---|---|
| Language | Python | Good at reading Excel files and exact amounts, and widely known |
| Web part | FastAPI, a Python tool for web apps | Takes requests from the screens and sends back answers. Works directly with the rules |
| Saved data | PostgreSQL, a database | Made for many people working at once, and safe to back up while in use |
| Uploaded files | A private store, apart from the database | No one can open a file by guessing its link |
| Tests | Run by themselves after every change | A new rule can't quietly break an old one |

### Parts

| Part | Its job | Built in |
|---|---|---|
| **Lists** | GST rates, and 17(5) HSNs | Step 2 |
| **Basic checks** | GSTIN, HSN, dates, amounts, invoice numbers | Step 3 |
| **Readers** | Turn each Excel file into clean rows | Steps 4 to 6 |
| **Saved data** | Clients, claims, master, 17(5) list, rows, changes | Step 7 |
| **Setup rules** | Clients, client box, new claim | Steps 8 and 9 |
| **Filling** | 2B → register → HSN, rate, category → rows → 17(5) | Steps 10 to 14 |
| **Checking** | Every review error and note | Step 15 |
| **Editing** | Changes, added rows, leave out, undo, saving answers | Steps 16 and 17 |
| **Export** | Summary and JSON | Steps 18 and 19 |
| **Link to the screens** | What each screen asks for and gets back | Step 20 |

### Folders

Whatever inward and outward both need is written once, in shared folders. Outward has its own folder beside inward, and what both reviews need is in `review`. See [outward_plan.md](outward_plan.md#folders).

| Folder in `backend/app` | Holds | Used by |
|---|---|---|
| `core` | Basic checks | Everything |
| `lists` | GST rates and 17(5) HSNs, kept as data files | Inward. Outward uses the rates |
| `readers` | One reader for each kind of file | Both |
| `storage` | Saved data | Everything |
| `setup` | Clients, client box, new claim | Both |
| `inward` | Filling, checking and editing the inward side. Its `review` folder is the Review screen | Inward |
| `review` | What the reviews of both sides share | Inward and outward |
| `outward` | The same for outward | Outward |
| `export` | Summary and JSON | Both |
| `web` | Link to the screens | Everything |

Filling and checking don't read files or save anything themselves. They take rows in and give rows back, so every rule can be tested alone.

---

## 3. Questions to settle

The rule files don't answer this. It has a suggestion, and isn't done until you agree.

| # | Question | Suggestion | Needed by |
|---|---|---|---|
| 1 | **Where the web app is kept online:** which hosting company, and who pays for it? | A small Linux server of a well-known one, in India. [It's ready to be put there](README.md#put-it-online) | Before going online |

**Settled**
- **One month's 2B in several files:** all are accepted if their invoices are different. The same invoice in two files shows "Uploaded twice". Now in [setup_rules.md](setup_rules.md#gstr-2b).
- **Web app:** the tool runs in the browser. It opens at Clients, after [signing in](tool_order.md#sign-in) with an email and a password kept in the tool itself.
- **Same invoice in an earlier claim:** shown as "Same invoice twice". Now in [inward.md](inward.md).
- **Credit and debit notes in the register:** matched only if the amounts also agree. Now in [tool_order.md](tool_order.md#3-match-with-the-register).
- **Exported claim with a mistake:** can be opened again. Filed stays locked. Now in [tool_order.md](tool_order.md#claims).
- **Credit note with a smaller ITC reduction**: the tax columns stay as in 2B, and Amount of Eligible ITC is the declared amount. Now in [inward.md](inward.md).
- **Invoice types other than Regular**: decided later, with 2B's other sheets.

**To confirm on the portal** (these don't hold up the building):
- Whether it accepts several JSON files for one claim, when there are more than 9,991 rows.
- Whether a claim for an earlier period is really refused once a later one is filed.

---

## 4. The steps

| Stage | Steps | At the end you can see |
|---|---|---|
| **A. Base** | 1 to 3 | Lists and basic checks giving right answers |
| **B. Reading** | 4 to 6 | Your files read correctly, with row counts and totals |
| **C. Setup** | 7 to 9 | Clients, claims and uploads, with their errors |
| **D. Filling** | 10 to 14 | 1A filled from real files |
| **E. Review** | 15 to 17 | Every error and note, and correcting them |
| **F. Export** | 18 and 19 | Summary and JSON |
| **G. Joining and final test** | 20 and 21 | The backend, ready for the screens |

You see the result after each stage, before the next one starts.

---

### Stage A. Base

#### Step 1. Set up the project
**Do**
1. Make a `backend` folder in the layout of [Folders](#folders). Each folder is made when its step starts, so none is empty.
2. Make the tests run with one command.
3. Block Excel files, saved data, passwords and JSON output from going to GitHub. The made-up test files are made when needed, so they aren't kept there either.
4. Write a small maker of test files. It builds a 2B, register and master in the same layout as the real ones, with made-up suppliers and valid GSTINs.

**Finished when**
- The made-up files open in Excel and look like the real ones.
- A real client file placed in the folder isn't picked up for GitHub.

#### Step 2. Built-in lists
**Rules:** [GST_list.md](GST_list.md), [17(5)_list.md](17%285%29_list.md)

**Do**
1. Put in the main rates and special rates, each with its From date, To date and HSNs.
2. Make "is this rate normal for this date and HSN?" It answers: main, special and fits, special but doesn't fit, or not in the list.
3. For credit and debit notes, accept any rate valid on or before the note date.
4. Make "which rate does this tax work out to?" It tries each rate for that date, allows ₹1, and picks the nearest if several fit.
5. Put in the 62 HSN codes for 17(5), each with its item, clause, hint and when ITC is allowed.
6. Make "does this HSN need a question?" It matches the start of the code both ways and prefers the longest match. For a short HSN, it gives every match.
7. Leave room for a From date on each 17(5) code, for the change proposed from 01-04-2027.
8. Add a test that compares both lists with their `.md` files, so they can't drift apart.

**Must pass**

| Given | Answer |
|---|---|
| 12%, dated 21-09-2025 | Normal |
| 12%, dated 22-09-2025, HSN 6406 | Unusual |
| 12%, dated 22-09-2025, HSN 6904 | Normal (bricks) |
| 28%, dated 31-01-2026, HSN 2402 | Normal. One day later: unusual |
| Credit note dated 10-10-2025 at 12% | Normal (old rate) |
| 3%, HSN 7113 | Normal. HSN 6406: unusual |
| Value 10.00, tax 1.80 | 18% (12% and 28% also fit within ₹1, but 18% is nearest) |
| Value 20,000, tax 3,000 | Not a normal rate (15%) |
| HSN 87032291 | Asks, under 8703 |
| HSN 9971 | Asks, and shows 997132, 997133, 997134 and 997135 |
| HSN 640610 | No question. Answer is No |

#### Step 3. Basic checks
**Rules:** [inward.md](inward.md), sections 1 and 2. [tool_order.md, Read and clean](tool_order.md#1-read-and-clean)

**Do**
1. **GSTIN:** remove spaces, make capitals, check the format, then the check digit. "Invalid" and "mistyped" are kept as two different results.
2. **HSN:** 4, 6 or 8 digits only. Always kept as text, so a zero at the front isn't lost.
3. **Dates:** read `03/03/2025`, `3-Mar-25` and real Excel dates. Write as dd-mm-yyyy. The day always comes first.
4. **Months:** `032025` for the claim, `03-2025` for the 2B period.
5. **Financial year** of a date: April to March.
6. **Amounts:** remove commas, round to 2 decimals (half a paisa goes up), up to 15 digits.
7. **Invoice number:** check its length and symbols. Refuse numbers made only of 0, `/` and `-`, as the utility does.
8. **Loose invoice number,** for matching: ignore symbols, spaces, capitals and zeros at the front of each number.
9. **Name:** remove `"` and `/`, extra spaces and hidden characters. Up to 100 characters.
10. **₹1 allowance:** one shared check, used only where the rules allow it.

**Where ₹1 is allowed, and where it isn't**

| Allowed | Must be exact, as the utility checks to the paisa |
|---|---|
| Items against 2B | Total Tax Paid = the taxes added up |
| Tax against value × rate | Eligible ITC not more than Total Tax Paid |
| Central Tax against State/UT Tax | Tax not more than Taxable Value |

**Must pass**
- 31-03-2025 is in 2024-25. 01-04-2025 is in 2025-26.
- `SF/007/24-25` and `sf-7-24 25` are the same loosely. `SF/7` and `SF/70` aren't.
- `31-02-2025` isn't a date. `BOX`, `64` and `392019010` aren't HSNs.
- A difference of 1.00 passes. 1.01 doesn't.

---

### Stage B. Reading the files

#### Step 4. Read GSTR-2B
**Rules:** [setup_rules.md, GSTR-2B](setup_rules.md#gstr-2b)

**What the real files showed**
- Headings take up two or three rows, and some are merged. So columns are found **by heading name**, not position.
- Dates are stored as text, and amounts as numbers.
- "Read me" may be missing. The March file didn't have it.
- "GSTR-1/IFF/GSTR-5 Period" is the **supplier's** period. It must not be taken as the 2B month.

**Do**
1. Open the file. If it's damaged, locked or not Excel, give "Can't read the file".
2. Find the B2B and B2B-CDNR sheets by exact name, so "B2B (ITC Reversal)" or "B2B(Rejected)" isn't used by mistake.
3. Join the heading rows, and find each needed column by its name.
4. Take the month and GSTIN from "Read me". If it's missing, take them from the file name.
5. Read each row until the data ends, and skip empty rows.
6. Keep the sheet and row number of each invoice, so any error can be traced back to the file.
7. List every cell that couldn't be read, with its sheet, row and column.
8. Count the rows in every other sheet. For B2BA and B2B-CDNRA, also note which original documents they amend.

**Must pass**
- The number of invoices and each total equal what Excel shows for the file.
- Moving a column, or adding one, doesn't change the result.
- A 2B without "Read me" but with a proper file name is accepted. Without both, it's refused.
- An empty B2B-CDNR sheet isn't an error. A missing one is.

#### Step 5. Read the purchase register
**Rules:** [setup_rules.md, Purchase register](setup_rules.md#purchase-register)

**What the real files showed**
- The two samples have different columns: one has City and KFC, the other doesn't. So again, columns are found by name.
- The first row is a title and the second has the headings.
- One invoice takes several rows, one for each item.
- The last row is a grand total.
- Some rows have no GSTIN, an HSN of "BOX", or hidden characters in Stock Group.

**Do**
1. Find the heading row and the columns by name.
2. Read Inv/Ref No, Inv/Ref Date, Party Name, GSTIN, Stock Item Name, Stock Group, HSN Code, Amount, and each tax's % and amount. Voucher No and Voucher Date aren't used for matching.
3. Skip the grand total row.
4. Accept a register without rate columns.
5. Leave out KFC (Kerala flood cess), as it's not GST and isn't in 2B.
6. Group the items by GSTIN + invoice number + financial year, and add up each group.
7. Keep items without a GSTIN aside. They can't match, but appear in "in the register but not in 2B".
8. Make a fingerprint of the file's contents, so the same file is caught even with a new name.

**Must pass**
- The items added up equal the register's own grand total.
- Both sample layouts give the same kind of result.
- The same file with another name gives "Uploaded twice".

#### Step 6. Read the master
**Rules:** [setup_rules.md, Master](setup_rules.md#master)

**Do**
1. Read the four columns by name. HSN may be stored as a number, so it's changed to text.
2. Accept categories in any capitals, and save them in the standard spelling.
3. Check each row by the client box rules. Rows with an error are kept and shown, but not used.
4. Keep an exactly repeated row once.

**Must pass**
- One bad row doesn't stop the others from being used.
- The same supplier + HSN with two categories is an error on both rows, and neither is used.

---

### Stage C. Setup

#### Step 7. Saved data
**Do**
1. Make these tables:

| Table | Holds |
|---|---|
| Clients | GST name, GSTIN, how they file |
| Master | Client, supplier GSTIN, name, HSN, category |
| 17(5) list | Client, HSN, item, answer, first found in |
| Claims | Client, From, To, status, 3B due dates, whether entered as an earlier claim |
| Files | Claim, kind, month, name, fingerprint, ticks |
| 2B invoices | As read from the file. Never changed |
| Register items | As read from the file. Never changed |
| 1A invoices | What each invoice has once, such as its number and date, where each came from, and the client's choices: left out, match removed, use 2B's amounts, 2B is wrong |
| 1A rows | Each row's own values, such as HSN, rate and amounts, and where each came from |
| Changes | What was changed, old value, new value, when |

2. For every filled cell, save its source: 2B, register, master, calculated, saved answer, or typed. Editing, notes and the summary depend on it.
3. Save each action fully or not at all, so a lost connection can't leave half a change.
4. Lock exported and filed claims against changes to the master and 17(5) list, by keeping their own copy of the rows.
5. When an exported claim is opened again, make it Draft and recheck it. A filed claim can't be opened until its filed mark is removed.
6. **Two people on one claim:** if someone else has changed the row meanwhile, don't overwrite it. Show the new value first.
7. Back up everything, and test that a backup can be brought back. It's done once a day, on one's own computer and online.

**Must pass**
- Closing the tool in the middle and opening it again loses nothing.
- Changing the master doesn't change an exported claim.
- One client's data never appears in another's.

#### Step 8. Clients, client box and new claim
**Rules:** [Screen 1](tool_order.md#screen-1-clients), [Screen 2](tool_order.md#screen-2-client-box), [Screen 3](tool_order.md#screen-3-new-claim), [setup_rules.md, Common rules](setup_rules.md#1-common-rules)

**Do**
1. **Clients:** add, list, and remove with everything kept for them, with their 5 errors. The backend also refuses a quarterly client, which the screen doesn't offer yet.
2. **Master:** add, change and remove rows, with the same checks as an upload.
3. **17(5) list:** add, change and remove rows, with its 3 errors.
4. **Claims:** list with status, mark as filed or undo it, and add earlier claims, with their 2 errors.
5. **New claim:** for each 2B's month, say if it can be claimed, and if not, why.
6. Check the time limit for **each** month of the claim: 2 years from its 3B due date, which can be changed.
7. Take "today" from India's time, for every future-date check.

**Must pass**
- Every error in the tables of Screens 1, 2 and 3 has a test that causes it, and one that just avoids it.
- March 2025 to May 2025 works as one claim across two financial years.
- With January 2025 filed, December 2024 is refused, and March 2025 is allowed.

#### Step 9. Upload
**Rules:** [Screen 3](tool_order.md#screen-3-new-claim), [setup_rules.md, Every file](setup_rules.md#every-file)

**Do**
1. Take in each file, work out its kind and month, and check every error of Screen 3. The client picks the months, or the 2Bs give them.
2. Give each error to its own file. An error in one file doesn't stop the others from being checked.
3. Ask for the final 2B tick only from Oct 2024.
4. Ask for the register tick only if a register is uploaded.
5. Allow the client to continue only when all are cleared. List what's left.
6. Allow replacing or removing a file. If filling was already done, do it again, and keep the client's own changes on invoices that are still there. *(This part is built with the filling, in Stage D.)*

**Must pass**
- 2Bs of February and April give a claim of three months, with "2B missing" for March.
- An invoice dated in February inside March's 2B gives no error.
- A March 2B holding an April invoice gives "Wrong month".
- No register at all is allowed.

---

### Stage D. Filling 1A

#### Step 10. Fill from 2B
**Rules:** [Fill from 2B](tool_order.md#2-fill-from-2b), [inward.md](inward.md) columns B to H, L to P and U

**Do**
1. Make one row for each 2B invoice or note.
2. Fill supply type, GSTIN, name, document type, number, date and 2B period. Leave Port Code blank.
3. Make credit note amounts positive.
4. If a tax in 2B is 0, leave it **blank**, not 0.
5. Leave a cell blank if 2B's value is unclear. The check in step 15 will show it.
6. Keep 2B's ITC Availability, and the declared ITC reduction on credit notes, for step 14.

**Must pass**
- The number of rows, and each total, equal the 2B.
- Reverse charge "Yes" gives the Reverse Charge supply type.

#### Step 11. Match with the register
**Rules:** [Match with the register](tool_order.md#3-match-with-the-register)

**Do,** in three rounds over all invoices, so a weaker match never takes an entry that an exact one needs:
1. **Exact:** same GSTIN, number and financial year.
2. **Loose:** the number differs only in symbols, spaces, capitals or zeros at the front, **and** the totals agree.
3. **Close:** another number, but the same GSTIN, date and amounts. Only if there's **one** such entry for the invoice, and one such invoice for the entry.

Then:

4. Use each register entry only once.
5. For a credit or debit note, the amounts must agree in every round. A minus sign in the register is ignored.
6. Keep the kind of match, and the register's number, for the grey note.
7. Keep the entries that weren't used, for the export summary.
8. List the 2B dates that no register covers.

**Must pass**
- Two possible close matches → no match.
- Same amounts but another date → no match.
- Same number and amounts under another or a blank GSTIN → no match.
- The same number in two financial years → matched to the right year.
- A credit note with the same number as a purchase, but other amounts → no match.
- Uploading the registers in another order gives the same matches.

#### Step 12. Compare the totals
**Rules:** [Compare the totals](tool_order.md#4-compare-the-totals)

**Do,** for each matched invoice, in this order:
1. Value and taxes agree within ₹1 → use the register's items.
2. Only the tax differs, and 2B's tax works out to a normal rate → put 2B's rate on every item and work out each item's tax from it. Keep the old rates for the note and the summary.
3. The register is 2, 3 or more times 2B, in value and in each tax → if every line is repeated exactly, use the lines once, with a grey note. If each line is the whole bill but the HSNs differ, or in any other case, mark "Entered more than once?".
4. Anything else → mark "Doesn't add up to 2B", or "More than 2B" if it claims more.

**Must pass**
- 2B: value 50,000, tax 9,000. Register: 50,000 at 5% and 12% items. All items become 18%, with a grey note.
- The same, but every item had one wrong rate: all become 18%, with no note, but listed in the summary.
- IGST in 2B but CGST and SGST in the register, with equal total tax → 1A shows IGST.
- Lines of 30,000 and 20,000, each entered 3 times → two rows, as in 2B, and nothing to do.
- Two real items of 25,000 with the same HSN → both are kept, as they add up to 2B.
- 45,000 + 20,000 + 15,000 + 20,000 → asks, as not every line is repeated.
- Value 3 times and tax 2 times → "More than 2B".

#### Step 13. HSN, rate, category and rows
**Rules:** [HSN, rate and category](tool_order.md#5-hsn-rate-and-category), [Make the rows](tool_order.md#6-make-the-rows)

**Do**
1. **HSN:** register, then the master if the supplier has only one, otherwise blank. If the master has several, keep them as choices.
2. **Rate:** 2B's rate from step 12, then the register's, then calculated. Blank if CGST % and SGST % differ.
3. **Category:** SAC 99 → Input Services. Otherwise from the master. Blank if the Stock Group is Fixed Asset but the master says Inputs.
4. **Join** items with the same HSN, rate and category into one row. Items with a blank HSN are joined only if they're the same item, so two unknown items aren't mixed.
5. **One row:** use 2B's amounts as they are.
6. **Several rows:** use the register's amounts, and put the small rounding difference on the largest row. If two are equally large, the first one.
7. **Cess:** on one row, from 2B. If split, blank on every row, for the client to type.
8. **Total Tax Paid:** add up exactly.

**Must pass**
- After rounding, the rows equal 2B to the paisa, and each row's tax still fits its rate within ₹1.
- An HSN of "BOX" with one HSN in the master → the master's HSN.
- The same HSN with two categories stays as two rows.

#### Step 14. 17(5) and eligibility
**Rules:** [17(5) and eligibility](tool_order.md#7-175-and-eligibility), [17(5)_list.md, How it's used](17%285%29_list.md#how-its-used)

**Do**
1. If the HSN is blank, wait.
2. Use the client's saved answer. If there's none and the HSN is on the built-in list, leave it blank to ask. If it's on neither, No.
3. Fill Eligible for ITC and its amount from the answer.
4. If 2B says ITC isn't available: No, and 0.
5. For a credit note with a smaller declared ITC reduction, and 17(5) No: Partially, and the declared amount.

**Must pass**
- All three answers, each with 2B's ITC Availability as Yes, No and blank.
- Partially leaves the amount blank, to be typed.
- A credit note with tax 1,800 and 1,000 declared gives Partially and 1,000. With "NA", it gives Yes and 1,800.

**End of stage D: first real test.** The March files are filled, and compared row by row with the March 1A workbook already made. Every difference is explained, and either the code or the rule is corrected.

---

### Stage E. Review

#### Step 15. Check everything
**Rules:** [Screen 4](tool_order.md#screen-4-review), [What the client reads](tool_order.md#what-the-client-reads), [inward.md, Rules across rows](inward.md#2-rules-across-rows)

Each error carries its name, its line with real figures, its cell, its row, and any choices, such as "Use 2B's amounts".

**Do**
1. **Check each cell,** in the order of the 1A columns:

| Column | Errors |
|---|---|
| Type of Inward Supply | Supply type missing |
| GSTIN of Supplier | GSTIN missing. GSTIN invalid. Client's own GSTIN |
| Name of Supplier | Name missing. Name too long |
| Type of Document | Document type missing |
| No./B/E No. | Number missing. Number too long. Symbol in the number |
| Date | Date missing. Date invalid. Date before GST. Date in the future. Date after the claim |
| HSN/SAC | HSN missing. Choose the HSN. HSN invalid |
| Tax Rate | Rate missing. CGST % and SGST % differ. Unusual rate |
| Category | Category missing. Wrong category. Inputs or Capital Goods? |
| Taxable Value | Value missing. Tax is more than value |
| Taxes | Tax missing. IGST with CGST or SGST. CGST and SGST differ. Tax doesn't match rate |
| Cess | Cess missing |
| Every amount | Amount invalid. Amount too long. Minus amount |
| Total Tax Paid | Total tax is wrong |
| 17(5) | 17(5) not answered |
| Eligible for ITC | Eligible for ITC missing. ITC availability unclear. Eligible for ITC is wrong |
| Amount of Eligible ITC | Eligible ITC missing. Eligible ITC too high |
| 2B period | 2B period invalid |

2. **Check each invoice:** Entered more than once? Doesn't add up to 2B. Not in 2B. Duplicate row. Details can't differ, as they're kept once for each invoice.
3. **Check between invoices:** Same invoice twice. Same note number. Shown on both, each naming the other's row. Also look for the same invoice in this client's other claims, and name that claim.
4. **Add the notes:** Close match. Repeat removed. 2B's rate used. Bill's amounts used. Changed from 2B.
5. **Hold back an error that depends on another.** With a blank HSN, category and 17(5) aren't shown yet. With a blank rate, "Tax doesn't match rate" isn't shown.
6. **Set the status:** the first error and how many more, else the note, else Ready, or Left out.
7. **Count** All, Errors and Ready, and how many rows have each status, for the filter. A row with only a note counts as Ready. Invoices left out are only under All, and aren't checked against others.
8. Accept a rate the client typed if value × rate gives the tax, even if it's not in the GST list.

**Must pass**
- Every error and note above has one test that causes it, one that just avoids it, and one on its exact wording.
- An invoice already exported in the February claim gives an error in the March claim. One left out in February doesn't.
- A row with three errors shows the first with "+2", and turns Ready only when the last is cleared.
- Every row is either Ready with every needed cell filled, or has an error. Nothing blank is ever Ready.
- Ready rows also pass the utility's own checks (step 19).

#### Step 16. Editing
**Rules:** [Editing and adding rows](tool_order.md#editing-and-adding-rows), [How correcting works](tool_order.md#how-correcting-works), [After every change](tool_order.md#after-every-change)

**Do**
1. **Change a cell.** Supplier or invoice details change on every row of the invoice. Others change only that row.
2. **Work out what follows:** total tax, eligibility and its amount, unless the client typed them.
3. **Changed HSN or rate:** look up the category and 17(5) again, but keep what the client typed.
4. **Add row** below the invoice's other rows, from a pop-up that fills what it can as the client types. It's refused until it's right, and so is an invoice that isn't in 2B.
5. **Work out taxes** as value × rate once an invoice has more than one row, as IGST or CGST + SGST, whichever 2B shows.
6. **Remove a row,** if it was added by hand, or if the invoice has other rows and doesn't add up to 2B.
7. **Leave out** an invoice, and bring it back.
8. **Choices:** use 2B's amounts, [2B is wrong](tool_order.md#when-2b-is-wrong), put 2B's details back, remove a close match, "Yes, use 2B's amounts", or pick the HSN of an invoice entered with several.
9. **Undo** any change, one at a time, back to the start.
10. **Join** two rows of one invoice that become the same, and number the rows again.
11. **Recheck** that invoice, and any it clashes with or did before. Not the whole sheet, so it stays quick. The **Recheck** button does the whole claim, and first fills what the master and 17(5) list have by now.

**Must pass**
- A 2B invoice of 10,000 with tax 1,500 is split into 5,000 at 12% and 5,000 at 18%. It equals 2B and turns Ready.
- With one of them still 200 short: "Doesn't add up to 2B", with how much the value and the tax are less.
- The bill has less than 2B, and the client confirms → Ready, with a grey note. Another amount is asked again.
- More than 2B can't be confirmed. For a credit note, less can't.
- A row for an invoice not in 2B is refused.
- Correcting a repeated invoice's number clears the error on **both**.
- After any set of changes, undoing all of them gives back exactly the first sheet.
- After any change, rechecking only that invoice gives the same result as rechecking everything.

#### Step 17. Save the answers
**Rules:** [What is saved](tool_order.md#what-is-saved)

**Do**
1. Save only when the recheck finds no error in the entry.
2. A new supplier + HSN and its category go to the master, and fill other rows of that supplier + HSN.
3. A 17(5) answer goes to the client's list, and fills other rows with that HSN.
4. Never change an answer already saved, or a cell the client typed.
5. For Partially, save only the answer.
6. Undoing a change also takes back what it saved and filled.

**Must pass**
- Typing one category clears that error on every row of the same supplier + HSN.
- Changing the category on one row doesn't change the master.
- Next month's claim uses the saved answers without asking.

---

### Stage F. Export

#### Step 18. Summary
**Rules:** [Screen 5](tool_order.md#screen-5-export)

**Do**
1. Run every rule once more on the whole claim. If anything is found, go back to Review.
2. Add up invoices and debit notes, and subtract credit notes.
3. Compare the totals with 2B, less the invoices left out. Any difference is explained by an amount the client corrected.
4. Prepare the other lists: left out, rates changed, close matches, repeats removed, values changed, in the register but not in 2B, dates not covered, other sheets, credit notes with a smaller ITC reduction, unreadable cells.

**Must pass**
- An unchanged claim equals 2B to the paisa.
- Every change made by the tool or the client appears in one of the lists.

#### Step 19. JSON
**Rules:** [section 5](#5-the-json-field-by-field) of this plan, taken from the utility's own code

**Do**
1. Write the JSON in the utility's layout and order.
2. Split above 9,991 rows, keeping each invoice in one file, and number each file from 1.
3. Read the finished file back, and compare it with the sheet: rows, totals and every value.
4. Rewrite the utility's inward checks separately, only for testing. Every exported row must pass them. As they're written apart from our rules, they can catch our own mistakes.
5. Without the reversal amounts, give "Reversals missing" and don't create the file. For testing, made-up reversal amounts are used.
6. Mark the claim as Exported only after the file is saved.

**Must pass**
- For the same small set of rows, our JSON and the utility's own JSON are the same. *You'll need to run the utility once in Excel for this, as it can't run here.*
- 9,991 rows make one file. 9,992 make two, and no invoice is cut.
- A name with a symbol such as `&` or `\` doesn't damage the file.

---

### Stage G. Joining and final test

#### Step 20. Link to the screens
**Do**
1. Give each screen what it needs:

| Screen | It can ask the backend to |
|---|---|
| All | A tour of the buttons for a new user, which can be skipped and shown again |
| Clients | List, search, add, remove |
| Client box | Show and change the master, 17(5) list and claims. Upload a master |
| New claim | Start a claim. Pick its months. Add, replace, remove and tick files. Show its months, and change a due date. Say what's left. Fill 1A |
| Review | Show rows by tab, status and search. Change, add, remove, leave out, choose, undo, recheck. Give counts, and the columns with errors |
| Export | Show the summary. Create the JSON |

2. Every answer carries the error's name and line, ready to show. The screens have no rules of their own.
3. Work on large files in the background, and show progress, so the browser doesn't stop waiting.
4. If something breaks, show a plain message and save the details for repair. Nothing already saved is lost.

**Must pass**
- A full claim, from adding a client to the JSON, runs through these requests alone, without any screen.

#### Step 21. Final test
**Do**
1. **March 2025,** with the real files: again compared with the March 1A workbook.
2. **November 2024,** with the real files: not used while building, so it shows how the tool does on files it hasn't seen.
3. **Hard cases,** with made-up files: no register, empty master, a mixed invoice, cess on a split invoice, credit notes at an old rate, several months, a repeated invoice.
4. **Size:** 10,000 rows filled within a minute, and an edit rechecked within a second, with five people working at once.
5. **By hand:** 25 rows of each kind, picked at random, checked by you against the bills.

**Finished when**
- Totals equal 2B in both months, with every difference explained.
- No wrong row is shown as Ready.

---

## 5. The JSON, field by field

Taken from the utility's own code, as no other file has it.

**Top of the file**

| JSON name | Holds | Written as |
|---|---|---|
| gstin | Client's GSTIN | Text |
| fromFp, toFp | From and To months | Text, mmyyyy |
| refundRsn | Always `INVITC` | Text |
| version | Always `3.0` | Text |
| rvslData | Two sets of reversal amounts, from 3B (later) | |
| stmt01A | All invoices | List |

`rvslData` has `rvslCGST` and `rvslOthr`. Each has tolIGST, tolCGST, tolSGST and tolCess, written as text with 2 decimals. The utility doesn't accept a blank; if there's no reversal, it wants 0.

**Each invoice**

| JSON name | 1A field | Note |
|---|---|---|
| sno | Serial number | Text. Counts invoices, not rows |
| istype | Type of Inward Supply | |
| stin | GSTIN of Supplier | |
| supNm | Name of Supplier | Capitals, as in the utility |
| idtype | Type of Document | |
| inum | No./B/E No. | Capitals |
| portcd | Port Code | Left out if blank |
| idt | Date | dd-mm-yyyy |
| rtnprd2B | GSTR-2B Return Period | mm-yyyy |
| hsn | The invoice's rows | List |

**Each row of an invoice**

| JSON name | 1A field | Written as |
|---|---|---|
| hnum | HSN/SAC | Text |
| txRt | Tax Rate | Number |
| txVal | Taxable Value | Number |
| iamt, camt, samt, cess | Integrated, Central, State/UT Tax, Cess | Number. 0 if blank |
| ttaxpd | Total Tax Paid | Number |
| catgry | Category | Text |
| itcavl | ITC Not Available u/s 17(5) | Text |
| itcelg | Eligible for ITC | Text |
| itcamt | Amount of Eligible ITC | Number |

Credit note amounts stay positive. The document type shows that they're subtracted.

---

## 6. Where each rule is built

So nothing is missed. Every line is done.

| Rule file | Section | Step | Done |
|---|---|---|---|
| setup_rules.md | Client | 8 | ✓ |
| | Claim period | 8 | ✓ |
| | Every file | 4, 5, 6, 9 | ✓ |
| | GSTR-2B | 4, 9 | ✓ |
| | Purchase register | 5, 9, 11 | ✓ |
| | Master | 6, 8, 17 | ✓ |
| | 17(5) list | 8, 14, 17 | ✓ |
| inward.md | Columns A to H, and U | 10, 15 | ✓ |
| | HSN/SAC, Tax Rate, Category | 13, 15 | ✓ |
| | Taxable Value, taxes, cess, total | 10, 12, 13, 15 | ✓ |
| | 17(5), Eligible for ITC, its amount | 14, 15 | ✓ |
| | Rules across rows | 11, 12, 13, 15, 19 | ✓ |
| tool_order.md | Screens 1, 2 and 3 | 8, 9 | ✓ |
| | The tool's work, 1 to 8 | 4, 5, 10 to 15 | ✓ |
| | Screen 4: status, errors and wording | 15 | ✓ |
| | Screen 4: editing, adding rows, correcting | 16 | ✓ |
| | Screen 4: what is saved | 17 | ✓ |
| | Screen 5 | 18, 19 | ✓ |
| | Wording on the other screens | 8, 9, 18 | ✓ |
| GST_list.md | All | 2, 12, 13, 15 | ✓ |
| 17(5)_list.md | Matching and answers | 2, 14, 17 | ✓ |

---

## 7. When the backend is finished

| # | Needed | Now |
|---|---|---|
| 1 | Every line in section 6 is ticked | ✓ |
| 2 | Every error and note has its tests, and all of them pass | ✓ |
| 3 | March 2025 and November 2024 equal 2B | ✓ |
| 4 | Our JSON is the same as the utility's for the same rows | **You:** run the utility once in Excel. Its checks and layout, rewritten from its code, already pass |
| 5 | The rule files and the code say the same thing | ✓ |
| 6 | No client data is on GitHub | ✓ |
| 7 | 25 rows of each kind are right | **You:** check them against the bills |

**Speed,** measured with five people editing at once while another 10,000 rows were filled: 10,000 rows took about 5 seconds to fill, and the longest edit 0.3 seconds.

**The screens are built too,** in [frontend](frontend/README.md), and `start.bat` runs the whole tool on one Windows computer. The steps are in the [README](README.md).

**After that:** [outward](outward_plan.md), which is built, [3B and reversals](tool_order.md#3b-check), also built, [sign-in](tool_order.md#sign-in) and daily backups, also built, then [putting it online](README.md#put-it-online).
