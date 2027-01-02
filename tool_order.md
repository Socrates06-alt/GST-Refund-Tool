# Unified order (Statement 1A)

How the tool works, screen by screen. It covers the screens of both sides, and the **inward** rules (2B sheets B2B and B2B-CDNR), for monthly filers only. The outward rules are in [outward_tool_order.md](outward_tool_order.md).

- Rules for each 1A column: [inward.md](inward.md)
- Setup rules in full: [setup_rules.md](setup_rules.md)
- HSNs to ask about under 17(5): [17(5)_list.md](17%285%29_list.md)
- GST rates by date: [GST_list.md](GST_list.md)

## The flow

| | Screen | What happens | Errors shown there |
|---|---|---|---|
| 1 | [Clients](#screen-1-clients) | Add clients | Client details |
| 2 | [Client box](#screen-2-client-box) | Claims, master (inward and [outward](outward_tool_order.md#client-box-outward-master)) and 17(5) list of one client | Master and 17(5) entries |
| 3 | [New claim](#screen-3-new-claim) | Pick the months and add the files | Files and claim period |
| – | [Tool's work](#the-tools-work) | Read, match, fill and check. No screen, no questions | – |
| 4 | [Review](#screen-4-review) | Check, and correct if needed | Invoices and rows |
| 5 | [Export](#screen-5-export) | Create the JSON | Export |

Files, Review and Export at the top of a claim can be clicked at any time. Until every file is right, Review and Export say **Upload the files first** or **Finish the files first**, with a button to the files. Once they're right, either one fills 1A by itself. The rows of an exported claim open again only after **Correct it**.

## Main rules

1. **Each error appears only on the screen where it's fixed.** File errors never reach the review.
2. **2B is the base.** Only invoices in 2B go into 1A. Nothing outside 2B can be added, even by hand.
3. **One set of rules, used twice:** first to fill the rows, then to check them.
4. **Nothing is hidden.** Whatever the tool can't fill is an error in the review. A [grey note](#status-column) shows a close match, a repeat removed, 2B's rate used, or a change from 2B.
5. **Every error stops the client from going ahead** until it's corrected. A **note** (grey) is only information and doesn't stop anything.
6. **Every cell can be edited, and rows can be added,** in the review, the master and the 17(5) list. Whatever is typed is checked by the same rules.
7. **Every error is short and clear:** a name of a few words, then one plain line saying what's wrong or what to do. It gives the actual figure where that helps. This applies on every screen.

**For a new user:** a small box points at one button at a time and says in one line what it does.
- It opens on the first visit to each screen. A button that comes later is explained the first time it's there.
- **Next** goes on, and **Skip** stops it on every screen. Clicking the button itself counts as Next.
- The **?** beside the title shows that screen's tour again.
- What was shown is remembered in that browser.

---

## Sign in

The tool asks for an email and a password before anything else. Both are kept only in the tool's own database, the password in a form no one can read back.

- **On one's own computer,** the client chooses them on the first start. Later, **Create account** on the same screen adds another, so it doesn't keep out someone who uses this computer. Online there's no such button: accounts are made on the server, so a stranger can't make one.
- Everyone with an account sees every client.
- It asks again after 7 days, or after **Sign out**. Then it opens where the client was.
- There's no limit on wrong tries, so online the password should be long and used nowhere else.
- The eye at the end of a password box shows what's typed. Another click hides it.
- **Account**, on the Clients screen, shows the email, **Change password**, which signs out every other browser, and **Sign out**.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | Email invalid | Not a full email | Types it in full |
| 2 | Password too short | Under 8 characters | Types a longer one |
| 3 | Password too long | Over 200 characters | Types a shorter one |
| 4 | Wrong email or password | Either is wrong. It doesn't say which | Checks both |
| 5 | Already added | The new account's email has one | Signs in with it, or opens `new-password.bat` |
| 6 | Wrong password | In Change password, the one used now is wrong | Types it again |

---

## Screen 1: Clients

The list shows each client with their latest claim and its status, and can be searched by name or GSTIN. Add any number of clients, by GST name and GSTIN. For now it's only for clients who file monthly, so it doesn't ask how they file.

**Removing a client:** the bin beside each one asks once, then removes the client with all their claims (exported and filed ones too), files, master and 17(5) list. It can't be undone.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | Name missing | Blank | Types it |
| 2 | GSTIN missing | Blank | Types it |
| 3 | GSTIN invalid | Wrong format | Corrects it |
| 4 | GSTIN mistyped | Check digit doesn't match | Corrects it |
| 5 | Already added | Same GSTIN is in the list | Opens the existing client |

---

## Screen 2: Client box

Each client has three parts.

### Master
It has two lists: **Inward**, below, and **Outward**, the HSN of each item sold, in [outward_tool_order.md](outward_tool_order.md#client-box-outward-master).

Columns: Supplier GSTIN, Supplier Name, HSN, Category.

- Upload it, or use **Add row** and type. Every cell can be edited. It can also start empty.
- New suppliers, HSNs and categories entered in the review are added here, once they pass the recheck.
- Rows with an error aren't used until they're corrected. The other rows are used.
- The same row repeated is kept once.
- Rows with an error come first. A row stays in its place while it's being corrected, and a new row comes at the top.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | File can't be read | Damaged, locked with a password, or not an Excel file | Uploads the right file |
| 2 | Columns missing | An expected column isn't there | Uploads the right file |
| 3 | No rows in the file | It has only its headings, such as the blank template | Fills it in, and uploads it again |
| 4 | Supplier GSTIN invalid | Blank, wrong format, mistyped, or the client's own | Corrects it |
| 5 | HSN invalid | Blank, or not 4, 6 or 8 digits | Corrects it |
| 6 | Category invalid | Blank, or not Inputs, Input Services or Capital Goods | Picks one |
| 7 | Category doesn't fit HSN | SAC 99 isn't Input Services, or goods are | Picks the right one |
| 8 | Two categories | Same supplier + HSN has different categories | Keeps one |

### 17(5) list
Shows only the HSNs **found in this client's claims**, with their answers. It starts empty. New ones answered in the review are added once they pass the recheck. The tool's built-in list isn't shown here.

Columns: HSN/SAC, Item, 17(5) answer, First found in.

| Client can | What happens |
|---|---|
| Change an answer | Used in draft and new claims |
| Add an HSN | The tool uses that answer, even if the HSN isn't on the built-in list |
| Remove an HSN | If it's on the built-in list, the tool asks again. If not, it goes back to No |

| # | Error | When | Client does |
|---|---|---|---|
| 1 | HSN invalid | Blank, or not 4, 6 or 8 digits | Corrects it |
| 2 | Answer missing | Not No, Yes or Partially | Picks one |
| 3 | HSN already in the list | Added twice | Edits the existing one |

### Claims
Every claim of this client, with its status:

| Status | Meaning |
|---|---|
| Draft | Still being worked on |
| Exported | JSON created |
| Filed | Client has marked it as filed on the GST portal |

An exported claim with a mistake can be opened again, and goes back to Draft. A filed claim is locked, unless the client removes its filed mark. A draft can be removed with its files, which frees its months.

Months claimed before using this tool can be entered here, so the tool can catch a repeat. They count as filed.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | Earlier claim's months invalid | Blank, From is after To, before July 2017, or a future month | Corrects them |
| 2 | Earlier claim's months already entered | They're in another claim | Corrects or removes one |

**Changes to the master or the 17(5) list never affect claims already exported or filed.**

---

## Screen 3: New claim

The client picks the months, From and To, and uploads each file in its own place: one for the 2B, the GSTR-1 and the 3B of each month, and one for each register. **Upload files**, at the top, takes all of them at once, and they can also be dropped anywhere on the screen. The tool tells which file is which. The rules of GSTR-1 and the sales register are in [outward's step 1](outward_tool_order.md#step-1-upload).

| File | Needed |
|---|---|
| **GSTR-2B** | For each month in the claim. If the portal gives a month in several files, all of them |
| **Purchase register** | Optional. One or more, including nearby months, expenses, and credit/debit notes |
| **GSTR-1** | For each month in the claim |
| **Sales register** | Optional. One or more |
| **GSTR-3B** (PDF, as filed, from the portal) | Optional. One for each month. See [3B check](#3b-check) |

**The months:**
- From and To are picked from a calendar of months, and a 3B due date from a calendar or by typing. Months before July 2017 and future months can't be picked.
- From and To start with the next month to claim, if there's an earlier claim. If one passes the other, both become that month. They can cross financial years.
- Months the client picked stay, whatever is uploaded.
- A 3B gives a month only if there's no 2B or GSTR-1 yet.
- If the client picks none and uses **Upload files**, the months run from the first 2B or GSTR-1 to the last, and change as files are added or removed.
- Uploading in a month's place picks that month.
- Once a 2B is uploaded, any month without one is shown as "2B missing".
- A 2B with an error in its month or GSTIN adds no month.
- The claim is saved once its months are picked or its first file is added. Until it has a month, it's called "New claim".
- The Claims list shows the next month to claim.

**The time limit:** the screen shows the last day to claim, 2 years from the 3B due date. The due date is taken as the 20th of the next month. If the time is over, that month's **3B due date** is shown to change, as it may have been extended. Once changed, it stays on the screen.

The client also ticks:
- "This is the final 2B, made after the IMS actions" (from Oct 2024)
- "These registers are for this client" (the registers don't show the client's GSTIN, so the tool can't check)

**Where an error is shown:** in the place where the client uploaded the file. That oval turns red, with a name of two words and an icon. Resting the mouse on it opens the file's name, what to do, **Replace** and **Remove**.
- A file added with **Upload files** has no place yet, so its error is shown where it belongs: on the line of its own month, even if that month isn't in the claim, or on its register's line.
- If the tool can't tell where it belongs, such as a damaged file, it isn't added, and a message says so: "scan.xlsx not added. Upload an Excel file without a password".

The errors:

| # | File | Error | When | Client does |
|---|---|---|---|---|
| 1 | Any | File can't be read | Damaged, locked with a password, or not an Excel file | Uploads the right file |
| 2 | Any | Sheet or columns missing | An expected sheet or column isn't there. 2B's "Read me" sheet is optional | Uploads the right file |
| 3 | Any | Wrong file | It has the sheets or columns of neither | Uploads the right file |
| 4 | 2B | 2B missing | A month from From to To has none | Uploads it |
| 5 | 2B | Uploaded twice | Two files have the same invoice | Removes one |
| 6 | 2B | Month can't be read | It's not in the "Read me" sheet or in the file name | Uploads the right file |
| 7 | 2B | Another GSTIN | GSTIN isn't the client's, or isn't in the "Read me" sheet or the file name | Uploads the right file |
| 8 | 2B | Before GST | Its month is before July 2017 | Removes it |
| 9 | 2B | Future month | Its month hasn't come yet | Removes it |
| 10 | 2B | Month already claimed | It's in another claim | Removes it |
| 11 | 2B | Earlier than a filed claim | A later period is already filed | Removes it |
| 12 | 2B | Other month | Its month is outside the From and To the client picked | Changes From or To, or removes it |
| 13 | 2B | Month gap | No months were picked, and a month in between can't be claimed, so one claim can't have both | Removes it, and claims it separately |
| 14 | 2B | Wrong month's 2B | It has a document dated after its month | Uploads the right file |
| 15 | 2B | Final 2B not ticked | From Oct 2024 | Ticks it, or uploads the final one |
| 16 | Register | Register uploaded twice | The same file again, which would double its items | Removes one |
| 17 | Register | Right client not ticked | – | Ticks it, or removes the file |

Shown beside the month's 3B due date, which opens the same way:

| # | Error | When | Client does |
|---|---|---|---|
| 18 | Date missing | Blank, or not a date | Types it |
| 19 | Time barred | More than 2 years from the due date | Corrects the due date, or removes the month's 2B |

The client continues once they're cleared.

**Not errors:**
- No purchase register: the tool uses 2B and the master.
- Register has no rate columns: the tool calculates the rate.
- A 2B month with no B2B or B2B-CDNR rows.

Problems **inside** the data, such as a wrong invoice number, don't appear here. They wait for the review.

---

## The tool's work

The tool does all of this by itself, without stopping.

### 1. Read and clean
- Removes extra spaces, commas in amounts, and `"` and `/` in names.
- Changes GSTINs to capitals and dates to dd-mm-yyyy.
- Rounds amounts to 2 decimals and makes credit notes positive.
- Counts unreadable cells as blank and lists them.
- Skips the register's grand total row.

### 2. Fill from 2B

| 1A field | From 2B | Rule |
|---|---|---|
| Type of Inward Supply | Supply Attract Reverse Charge | No or N → Inward Supplies from Registered Persons. Yes or Y → Inward Supplies liable to Reverse Charge (Registered Persons) |
| GSTIN of Supplier / Self GSTIN | GSTIN of supplier | Copied |
| Name of Supplier | Trade/Legal name | Copied |
| Type of Document | B2B: the sheet. B2B-CDNR: Note type | B2B → Invoice/Bill of Entry. B2B-CDNR → Credit Note or Debit Note |
| No./B/E No. | Invoice number / Note number | Copied |
| Port Code | – | Left blank |
| Date | Invoice Date / Note date | dd-mm-yyyy |
| GSTR-2B Return Period | Tax Period + Financial Year ("Read me" sheet), or the file name if there's no such sheet | mm-yyyy |

### 3. Match with the register

| Key | 2B | Register |
|---|---|---|
| GSTIN | GSTIN of supplier | GSTIN |
| Invoice number | Invoice number / Note number | Inv/Ref No (not Voucher No) |
| Financial year | From Invoice Date / Note date | From Inv/Ref Date (not Voucher Date) |

| Result | When | Then |
|---|---|---|
| **Matched** | Same key, or the number differs only in symbols, spaces, capitals or leading zeros and the totals agree | Uses the register's items |
| **Close match** | Same GSTIN, amounts and date, but a different number, and only one such entry | Uses the register's items, and shows the grey note "Close match" |
| **Not in the register** | Neither | Fills what it can from 2B and the master. The client types the rest in the sheet |

- If an entry has the same number and amounts but its GSTIN is blank or different, it isn't matched, as it may be another supplier's.
- The client can't match an invoice by hand. If the tool can't match it, the client types the blank cells from the bill.
- A credit or debit note is matched only if the amounts also agree, as the register doesn't say if an entry is a purchase or a note. Otherwise it counts as not in the register.
- 1A always uses 2B's invoice number and GSTIN.
- Not being in the register isn't an error by itself. Only the cells left blank are errors.
- If no register was uploaded, every invoice uses 2B and the master.

### 4. Compare the totals
The items' taxable value and tax amounts must add up to 2B. Differences up to ₹1 are ignored.

**If only the tax differs, use 2B's rate.** This applies when:
1. The invoice is in the register.
2. The values agree, within ₹1.
3. 2B's tax works out to a rate in the [GST list](GST_list.md) for that date.

The tool then puts 2B's rate on every item and works out each item's tax from it, so the invoice equals 2B.

If the tax is right but booked under the wrong head (IGST instead of CGST and SGST, or the other way round), the register's rates stay and the tax moves to 2B's head.

The client does nothing. If the register shows different rates for the items, the rows get the grey note "2B's rate used", so the bill can be checked. Every changed rate is also listed in the export summary.

**If the register is 2, 3 or more times 2B,** the invoice may be entered more than once. The taxable value and every tax amount must be the same number of times 2B's, within ₹1. Then the tool looks at the register's lines:

| # | The lines | Example, where 2B has 50,000 | Then |
|---|---|---|---|
| 1 | Every line is repeated exactly, that many times | 30,000 + 20,000, and again 30,000 + 20,000 | The tool uses them once. The client does nothing. The row gets the grey note "Repeat removed", and it's in the export summary |
| 2 | Each line is the whole bill, but their HSNs differ | 6401 with 50,000 and 6402 with 50,000 | The review asks "Entered more than once?", and the client picks the HSN on the bill. 1A gets one row, with 2B's amounts |
| 3 | Anything else | One line of 1,00,000 | The review asks "Entered more than once?". With **Yes, use 2B's amounts**, each row gets its share: half if it's 2 times, a third if it's 3 times |

- **A line is repeated** if its HSN, tax rate, taxable value, and IGST, CGST and SGST amounts are the same as another's. The voucher number and the item's name don't matter, and an HSN such as "BOX" counts as blank. If even one line isn't repeated, nothing is removed.
- If the lines already add up to 2B, none is removed, even if two are the same: both are on the bill.
- The repeat is removed only from 1A. The note asks the client to remove it from their books.

**Any other difference** goes to the review as "Doesn't add up to 2B", or "More than 2B", such as 2.4 times, or a value of 3 times with a tax of 2 times. An invoice never has both errors.

### 5. HSN, rate and category

| Field | 1st | 2nd | Otherwise |
|---|---|---|---|
| **HSN/SAC** | Register, for each item | Master, if the supplier has only one HSN | Blank |
| **Tax Rate** | Register: IGST %, or CGST % + SGST % when equal. If only the tax differs from 2B, 2B's rate (step 4) | Calculated: tax ÷ taxable value, without cess | Blank |
| **Category** | SAC 99 → Input Services | Master, by Supplier GSTIN + HSN | Blank. Never guessed for goods |

If the register's HSN isn't 4, 6 or 8 digits, such as "BOX", it counts as blank and the master is used.

If the item's Stock Group is Fixed Asset in the register but the master says Inputs, the category is left blank, so the client picks it.

If CGST % and SGST % differ in the register, the rate is left blank, unless step 4 has already used 2B's rate.

**The rate is calculated when:**

| When | Figures used |
|---|---|
| Invoice isn't in the register | 2B total |
| Register has no rate | One item → 2B. Several items → each item's own tax ÷ Amount |

If the tax agrees with a rate in the [GST list](GST_list.md) for that date within ₹1, that rate is used. Otherwise the calculated rate is filled and shown as an error, "Unusual rate". It's written as `18`, not `18%`.

#### Category suggestions
When a row's category is blank because its supplier + HSN isn't in the master, the tool asks these three questions, in this order, and stops at the first yes:

| # | Question | If yes |
|---|---|---|
| 1 | Is the item's Stock Group **Fixed Asset** in the register? | Suggests Capital Goods |
| 2 | Do other suppliers in the master have the **same HSN**, all with one category? | Suggests that category |
| 3 | Do the other items in the **same Stock Group** whose category is in the master all have one category? | Suggests that category |

**Rules**
1. If other suppliers have the HSN with different categories, it stops at question 2 and suggests nothing.
2. If nothing is suggested, the client picks the category in the review, as now.
3. A suggestion is never filled until the client confirms it.
4. An invoice that isn't in the register, or a register without Stock Group, has only question 2. "Primary" isn't a stock group.
5. SAC 99 needs no suggestion, as it's always Input Services. A row without an HSN gets none until it has one.
6. If only some rows of a supplier + HSN are under Fixed Asset, nothing is suggested, as one category can't be right for all of them.
7. If the register says Fixed Asset but the master says Inputs, it stays the error "Inputs or Capital Goods?", and nothing is suggested.

**Example**

| Supplier | HSN | Stock Group | Answer | Suggestion |
|---|---|---|---|---|
| D | 8452 | Fixed Asset | Question 1: yes | Capital Goods |
| C | 640620 | SOLES | Question 2: suppliers A and B have it, both as Inputs | Inputs |
| E | 3506 | GLUE | Question 3: the other GLUE items are all Inputs | Inputs |
| F | 4819 | PACKING | Question 3: some PACKING items are Inputs, some Capital Goods | None |

**In the review**
1. **Suggestions**, a button at the top of the inward sheet, shows how many there are, and lists them all, as in [outward](outward_tool_order.md#suggestions): the supplier, the HSN, the suggested category, and why. Those with the same category for the same reason are together.
2. They all start **unticked**. The client ticks the ones that are right, and picks the category of the others in the review.
3. Resting the mouse on a heading, or clicking it, says why it's suggested and what to do. Each heading has a tick for its whole group. It ticks or clears every suggestion under it, and the client can still change any one of them.
4. A counter at the top, such as **Fills 12 rows**, changes with each tick. **Fill**, at the end, fills the ticked ones on every row of that supplier + HSN in the claim. Before that, the client is reminded that they're saved in the master and used every month.
5. **Undo** takes it back in one go.

### 6. Make the rows
Items of one invoice with the same HSN, rate and category become one row.

| | One row | Split into rows |
|---|---|---|
| Taxable Value | 2B | Register Amount |
| IGST, or CGST and SGST | 2B | Register, or value × 2B's rate if step 4 changed it |
| Cess | 2B | 2B, on the row where the client types it |

- Split rows must add up to 2B. Small rounding differences go to the largest row.
- Supplier and invoice details are repeated on every split row.
- Taxes that don't apply stay blank, not 0.
- **Total Tax Paid** = IGST, or CGST + SGST, plus cess if any.

### 7. 17(5) and eligibility
Done for each row, once its HSN is filled:

1. HSN is in this client's 17(5) list → use the saved answer.
2. If not, HSN is on the [built-in list](17%285%29_list.md) → leave blank and ask in the review. If a short HSN, such as 9971, matches several codes, all of them are shown.
3. If not on either → **No**.

| ITC Not Available u/s 17(5) | Eligible for ITC | Amount of Eligible ITC |
|---|---|---|
| No | Yes | Total Tax Paid |
| Yes | No | 0 |
| Partially | Partially | Client types it for each row |

If 2B says ITC Availability is No, Eligible for ITC is No and the amount is 0, whatever the 17(5) answer.

If 2B says No under "Whether ITC to be reduced" for a credit note, nothing is to be taken back. When 17(5) is No, Eligible for ITC is then No and the amount is 0.

If 2B shows a credit note with a smaller amount of ITC to be reduced, and 17(5) is No, Eligible for ITC is Partially and the amount is the one in 2B. The tax columns don't change. For example, tax 1,800.00 with 1,000.00 to be reduced gives 1,000.00. If the note is split into rows, the client types each row's share, as 2B gives one amount for the whole note.

### 8. Check
The same rules run on every row, and then across rows. Everything found goes to the review.

---

## Screen 4: Review

One sheet, the same as the 1A inward sheet: all 21 columns, with the same names and in the same order, and filters. The only extra column is **Status**, after Sr. No. Both stay in view while scrolling, and Status isn't exported. Everything to **check, and correct if needed** is in the sheet itself, each with its reason. There's no side panel. [Every cell can be edited, and rows can be added](#editing-and-adding-rows).

### Status column
Each row shows one status:

| Status | Meaning | Stops the export |
|---|---|---|
| **The error**, such as "HSN missing" (red) | Something is blank or wrong | Yes |
| **The note**, such as "Close match" (grey) | Information only. Nothing has to be done | No |
| **Ready** (green) | Nothing to do | No |
| **Left out** (grey) | The client left the invoice out | No |

The sheet has three filters: **All**, **Errors** and **Ready**. Rows with only a note show under Ready, and invoices left out under All.

**Status filter:** the filter icon beside them shows only the rows with the statuses picked. It lists only what the claim has, with how many rows, those with the most first:

| Under | It lists |
|---|---|
| **All** | Every error, Ready, every note, and Left out |
| **Errors** | Only errors |
| **Ready** | Ready, Close match, Repeat removed, 2B's rate used and Changed from 2B |

- A row is found by any of its errors, not only the first one in Status.
- All unusual rates are one line, "Unusual rate".
- Each has a tick circle before it. Several can be ticked, and rows with any of them are shown. The list stays open meanwhile, and its first line clears them all.
- Once the last row with a status is corrected, and no [changed row](#changed-rows) is being kept, it's no longer ticked. With none left, the whole tab is shown again.
- Picking another tab clears it.
- The list closes once the mouse rests on a row's status, which then opens as usual, or on a click anywhere else.
- The icon is black while any is picked, and resting the mouse on it shows which.

<a id="leave-out-all"></a>**Leave out all:** a button beside the filter, such as **Leave out all 16**. It leaves out every invoice with the errors ticked, in one click.
- It's there only if each error ticked is one that leaving out can answer: "Tax missing", "CGST and SGST differ", "Date before GST" or "Date after the claim". Two invoices or more must have them.
- With a search, it's only the invoices found.
- It asks once, and **Undo** brings them all back.
- Any other error has to be corrected, or its invoice left out by itself.

<a id="changed-rows"></a>**A changed row stays:** whatever tab, status filter or search is on, a row the client changes stays where it is, through each of its errors and once it's Ready.
- If the invoice has several rows, those on the screen stay with it, and so does a row just added.
- The counts on the tabs change straight away.
- Rows only filled with the same answer go once they no longer match, and so do those filled from Suggestions.
- It ends when the client picks a tab or a status, searches, clicks **Recheck** or opens the review again. Rows that no longer match go then.

**Flagged:** a button under **Errors**, beside the filter, so the client doesn't have to scroll sideways.
- Off, the sheet has every 1A column. On, it has only Status, the supplier's name, the invoice number, the taxable value, and the columns with an error in the rows shown.
- What's needed to correct an error comes with it: the HSN with a category or 17(5) answer, the rate and the other taxes that row has with an amount, and the GSTIN with a number that isn't in 2B or comes twice.
- With the filter on "HSN missing", it's only the columns with errors in those rows.
- The button is black while it's on. It stays as the client left it, on that computer.
- Clicking a note whose column is hidden shows the whole sheet again.

**If a row has more than one error:**
- Status shows the first one and how many more there are, such as "HSN missing +2".
- Clicking it lists all of them, each with [what it means and what to do](#what-the-client-reads). Clicking one goes to its cell. Any fixes are small buttons just below it. **Remove this row** and **Leave out invoice** are side by side at the bottom, below a line. The second one says how many rows go, such as "Leave out invoice (all 3 rows)".
- "Choose the HSN" has a button for each HSN the master has for that supplier, with its category. One click fills it. The cell itself has the same HSNs in a dropdown. "Entered more than once?" has one for each HSN in the register, if they differ.
- Every wrong cell is coloured, so all of them are seen without opening the list.
- The row stays red until its last error is cleared.
- An error that depends on another waits for it. If the HSN is blank, a missing category or 17(5) answer isn't shown yet, as the HSN may fill it. If the rate is blank or unusual, the tax isn't checked against it yet. If the invoice isn't in 2B, nothing else is shown.

**Notes can be edited.** Clicking a note shows its details and choices:

| Note | Shows | Client can |
|---|---|---|
| **Close match** | The invoice number in 2B and in the register | Change the HSN/SAC, rate or category, or remove the match. The invoice then counts as not in the register |
| **Repeat removed** | How many times the invoice is in the register, and both totals | Do nothing here. The extra entry is to be removed from their books |
| **2B's rate used** | The tax and rates in the register, and in 2B | Type another rate, or [add rows](#editing-and-adding-rows) for the other items |
| **Bill's amounts used** | 1A's and 2B's amounts, as the client [confirmed that 2B is wrong](#when-2b-is-wrong) | Use 2B's amounts again. If there are several rows, correct them |
| **Changed from 2B** | 2B's own value, and the new one | Put 2B's details back |

If a row has an error too, the error comes first, and the note is in its list.

**Other choices:** resting the mouse on the status of any row, or clicking it, also offers **Leave out invoice**, which takes out all its rows. A row added by hand has **Remove this row** instead, which takes out only that row. If an invoice with several rows doesn't add up to 2B, any of its rows can be removed, as the register may have an item that isn't on the bill. There's no separate column for these. Only a mixed invoice, shown as "Unusual rate, whole invoice", also has **Add row** here, and [**Split by rates**](#split-by-rates) if it isn't in the register. For any other invoice, it's only at the top.

### Editing and adding rows
**Editing:** every cell of all 1A columns can be edited, whether it has an error or not. Only two aren't typed: Sr. No., which the tool numbers again after each change, and Status, which comes from the rules.

| When the client changes | Then |
|---|---|
| Supply type, GSTIN, name, document type, number, port code, date or 2B period | All rows of that invoice change with it, and get the grey note "Changed from 2B" |
| Taxable value, a tax or cess | The invoice must still equal 2B within ₹1, unless the client [confirms that 2B is wrong](#when-2b-is-wrong). If not, it's an error, and **Use 2B's amounts** puts them back |
| Any tax or cess | Total Tax Paid and Amount of Eligible ITC are calculated again. They can also be typed |
| ITC Not Available u/s 17(5) | Eligible for ITC and its amount follow. They can also be typed |

If 2B's own amounts have an error, such as Central Tax and State/UT Tax being different, the corrected amounts are accepted even though they differ from 2B.

#### Value, rate and tax together
The tax is value × rate. If the client changes one of them and they no longer agree, a small pop-up opens below the cell to correct, and suggests its new amount. Nothing changes until they click **Use**.

For a value of 48,200 at 18%, with tax of 8,676:

| The client changes | The pop-up asks | Example |
|---|---|---|
| The rate | Change the tax too? | Rate 12%: **Use 5,784.00** |
| The value | Change the tax too? | Value 40,000: **Use 7,200.00** |
| The tax | Change the rate too? | Tax 2,410: **Use 5%** |
| Two of them | Only about the third | Value 40,000 and tax 4,800: **Use 12%** |

- **Use** fills it. A tax goes under the heads 2B has: Central Tax and State/UT Tax, half each, or Integrated Tax. Undo takes it back.
- **Keep** leaves it as it is, and so does Escape or a click elsewhere. "Tax doesn't match rate" then stays in Status.
- The client can go on typing. The suggestion is worked out again after each change, and the pop-up closes once the three agree.
- The taxable value is never suggested.

**It doesn't open if:**
- The tax would be more than 2B's. For a credit note, if it would be less.
- The rate isn't a GST rate on that date and for that HSN, such as 8.06% or 15%.
- The rate and the tax were both typed, and they don't fit the value. The value may be the wrong one.
- Only one of Central Tax and State/UT Tax is typed. It waits for the other.
- The invoice has several rows, and its value or rate is changed. The tax is then calculated without asking.

With a tax less than 2B's, the client still has to [confirm that 2B is wrong](#when-2b-is-wrong).

#### When 2B is wrong
The supplier may have typed a wrong amount in their GSTR-1, so 2B can differ from the bill. 1A has the one that claims less, and never more than 2B:

| | Tax on the bill | Tax in 2B | In 1A |
|---|---|---|---|
| Invoice or debit note, 2B is more | 9,000 | 10,000 | 9,000, once the client confirms |
| Invoice or debit note, 2B is less | 10,000 | 9,000 | 9,000. The rest waits until the supplier corrects it |
| Credit note, 2B is less | 1,200 | 1,000 | 1,200, once the client confirms, as a note reduces the ITC |
| Credit note, 2B is more | 1,000 | 1,200 | 1,200 |

1. The client types the bill's amounts. The error then offers **2B is wrong, use the bill's**.
2. Once clicked, the error goes, and the row gets the grey note "Bill's amounts used", with both amounts. Undo takes it back.
3. It's only for these amounts. If 1A or 2B changes later, the tool asks again.
4. It isn't offered if a value or tax is blank, or the tax is under another head, such as IGST instead of CGST and SGST.
5. The export summary lists these amounts under "Changed from 2B", so the supplier can be asked to correct them.

If GSTR-3B already has 2B's higher amount, the [3B check](#3b-check) shows the difference.

2B's original values are always kept, for matching and for the export summary. **Undo** takes back any change, one at a time, with what it saved and filled. Uploading another file starts it afresh.

**Adding rows:** **Add row**, at the top of the sheet beside the search, opens a pop-up for the whole row. For a mixed invoice, it's also in the Status list. It's used when an invoice has more than one HSN or rate, and every invoice can have more rows.

1. The client types the GSTIN and number of an invoice in 2B. If they had clicked a row, those are there already. The supplier's name, the type of document and the date show below, to see it's the right one.
2. The client types the HSN/SAC, Tax Rate and Taxable Value from the bill. The tool fills the rest as they type: the category from the master, the taxes as value × rate (IGST or CGST + SGST, whichever 2B shows), the total, 17(5) and eligibility. All of them can be changed.
3. **Add** checks the row. Until then no error is shown. If something is wrong, it shows below its box, and nothing is added until it's right.
4. The row comes below the invoice's other rows. The tab, filter and search stay as they were. **Undo** takes it back in one go.
5. The client then corrects the value and rate on the first row. Until the rows equal 2B, the invoice shows "Doesn't add up to 2B", with how much the value and tax are less or more.

- If a row of that invoice has the same HSN, rate and category, the amounts are added to it, and there's no new row.
- A category or 17(5) answer typed here is [saved](#what-is-saved) as from the sheet.
- **An invoice that isn't in 2B can't be added.** It's refused, with "Not in 2B". A draft made earlier can still have such a row. It stops the export until its GSTIN or number is corrected, or it's removed.
- An invoice that was left out must be brought back first.
- The master and 17(5) list have the same **Add row** pop-up in the [client box](#screen-2-client-box), checked by the same rules. **Add earlier claim** and **Add client** work the same way.
- After adding a row, the invoice must still equal 2B, within ₹1, unless the client [confirms that 2B is wrong](#when-2b-is-wrong).
- "In 2B" means the B2B and B2B-CDNR sheets of the 2Bs uploaded for this claim.

#### Split by rates
For a bill with two rates that isn't in the register. 2B has only its totals, so the row has a rate such as 8.06%. **Split by rates**, in the Status list of "Unusual rate", makes it two rows. The client enters no amounts.

1. They pick the two rates on the bill. One is from those below 8.06%, and the other from those above it, as on that date.
2. The tool works out the value and tax at each rate. Only one split gives 2B's tax:

| | Taxable Value | CGST | SGST |
|---|---|---|---|
| 5% | 13,622.00 | 340.55 | 340.55 |
| 18% | 4,200.00 | 378.00 | 378.00 |
| Total in 2B | 17,822.00 | 718.55 | 718.55 |

3. They compare these with the bill, and enter the HSN and category of each item. The HSNs the master has for the supplier are in a dropdown, and the category comes from the master.
4. **Split** checks the rates, HSNs and categories, as **Add** does. Both rows then come in place of the one. **Undo** takes it back in one go.

- The value is worked out from the tax, which is rounded on the bill. So it's in whole rupees if that gives the same tax. Otherwise it can be a little off, and is corrected in the sheet.
- It's only for a bill with the same totals as 2B. If 2B has more, the client uses **Add row**, and [confirms that 2B is wrong](#when-2b-is-wrong).
- With three rates or more, or with cess, 2B's totals aren't enough, so it's **Add row**.
- Two rates can also come to a real one, such as 5% and 18% to exactly 12%. The tool can't tell that from 2B, so there's no error. The client corrects the row and uses **Add row**.
- It isn't in the outward sheet, as GSTR-1 has the value at each rate.

### Errors in each column

| 1A field | Error | When | Client does |
|---|---|---|---|
| **Sr. No.** | – | Tool numbers it | – |
| **Type of Inward Supply** | Reverse charge unclear | Blank, or not Yes/No (or Y/N) in 2B | Picks the type |
| **GSTIN of Supplier** | Missing | Blank | Types it |
| | Invalid | Wrong format | Corrects it |
| | Mistyped | Check digit doesn't match | Corrects it |
| | Client's own GSTIN | Same as the client's | Corrects it, or leaves the invoice out |
| **Name of Supplier** | Missing | Blank | Types it |
| | Too long | Over 100 characters | Shortens it |
| **Type of Document** | Note type unclear | Blank, or not Credit Note or Debit Note | Picks it |
| **No./B/E No.** | Missing | Blank, or made only of 0, `/` and `-` | Types it |
| | Too long | Over 16 characters | Corrects it |
| | Symbol not allowed | Has anything except letters, digits, `/` and `-` | Corrects it |
| **Port Code** | – | Blank, unless the client types it | – |
| **Date** | Missing or invalid | Blank, or not a real date | Types it |
| | Before GST | Before 01-07-2017 | Corrects it |
| | Future date | After today | Corrects it |
| | After the claim period | After the To month | Corrects it, or leaves the invoice out |
| **HSN/SAC** | Missing | Blank. Not in the register, and the master has none for that supplier | Types it |
| | Choose the HSN | Not in the register, and the master has several | Picks one, or types another |
| | Invalid | Not 4, 6 or 8 digits | Corrects it |
| **Tax Rate** | Missing or invalid | Blank, or not a valid number | Types it |
| | Unusual rate, whole invoice | Calculated from 2B's total and not in the [GST list](GST_list.md) for that date, or a special rate that doesn't fit the HSN: mixed or odd | [Adds rows](#editing-and-adding-rows) for the items, or types the rate if there's only one item |
| | CGST % and SGST % differ | In the register. The rate is left blank | Types the rate from the bill |
| | Unusual rate, one item | Register item's rate isn't in the [GST list](GST_list.md) for that date, or is a special rate that doesn't fit the HSN | Types the rate from the bill |
| **Category** | Missing | Goods, and supplier + HSN isn't in the master | Picks it |
| | Doesn't fit HSN | SAC 99 isn't Input Services, or goods are | Corrects it |
| | Inputs or Capital Goods? | Stock Group is Fixed Asset in the register, but the master says Inputs. The cell is left blank | Picks one |
| **Taxable Value** | Missing or invalid | Blank, or not a number | Types it |
| | Less than the tax | IGST, or CGST + SGST, is more than the value | Corrects it, or leaves the invoice out |
| **Integrated Tax** | IGST with CGST or SGST | Both are filled | Clears the wrong one |
| | No tax | IGST, CGST and SGST are all blank | Types it, or leaves the invoice out |
| | Doesn't match the rate | Isn't value × rate, by more than ₹1 | Corrects the rate, or adds rows |
| **Central Tax, State/UT Tax** | One is missing | Only one is filled | Types the other |
| | Doesn't match the rate | Isn't value × rate, by more than ₹1 | Corrects the rate, or adds rows |
| | Amounts differ | Central Tax and State/UT Tax differ by more than ₹1. They should always be equal | Corrects them, or leaves the invoice out |
| **Cess** | Missing | The register's items split the invoice, and it has cess | Types it on that item's row |
| **Any amount** | Too long | Over 15 digits | Corrects it |
| | Minus amount | On an invoice or debit note | Corrects it |
| **Total Tax Paid** | Doesn't add up | Typed, and isn't IGST + CGST + SGST + cess | Corrects it |
| **ITC Not Available u/s 17(5)** | Not answered | HSN is on the built-in list and has no saved answer | Picks No, Yes or Partially |
| **Eligible for ITC** | Missing | Blank | Answers 17(5) |
| | 2B's ITC Availability unclear | Blank, or not Yes or No in 2B | Picks Yes or No |
| | Doesn't agree with 17(5) | Not as in the table in [step 7](#7-175-and-eligibility), unless 2B says ITC isn't available, or shows a smaller ITC reduction, or none, on a credit note. Then it must agree with 2B | Corrects either one |
| **Amount of Eligible ITC** | Missing or invalid | Blank or not a number, such as when 17(5) is Partially | Types it |
| | Too high | More than Total Tax Paid, or more than 0 when Eligible for ITC is No | Corrects it |
| **GSTR-2B Return Period** | Missing or invalid | Blank, or not mm-yyyy | Corrects it |

### Errors in the whole invoice and across rows

| Error | When | Client does |
|---|---|---|
| Entered more than once? | The register is [2, 3 or more times 2B](#4-compare-the-totals), and the lines aren't repeated exactly | Picks the HSN on the bill, if the HSNs differ. Otherwise picks "Yes, use 2B's amounts". If it wasn't entered again, corrects the rows |
| Doesn't add up to 2B | The register's value or taxes differ by more than ₹1, and [2B's rate](#4-compare-the-totals) can't settle it, or the client changed an amount. Nothing claims more than 2B | Adds, removes or changes items until they match, uses 2B's amounts if there's only one row, or [confirms that 2B is wrong](#when-2b-is-wrong) |
| More than 2B | The same, but the value, tax or cess of an invoice or debit note is more than 2B | Corrects it, or uses 2B's amounts. It can't be confirmed |
| Less than 2B | The same, but the value, tax or cess of a credit note is less than 2B | Corrects it, or uses 2B's amounts. It can't be confirmed |
| Not in 2B | An added row's GSTIN and number aren't of any invoice in 2B. A new row is refused, so only an earlier draft can have it | Corrects them, or removes the row |
| Same invoice twice | Same GSTIN, document type, number and financial year comes twice in 2B, even in two months, or after a number or GSTIN is edited. Also when it's in another claim of this client and wasn't left out there. It isn't merged, as that would double the ITC | Leaves out one, or corrects the number or GSTIN |
| Same note number | A credit note and a debit note have the same GSTIN, number and financial year | Corrects or leaves out one |
| Duplicate row | Rows of one invoice still have the same HSN, rate and category after merging. Shouldn't happen; checked for safety | Corrects or removes one |

An error between two invoices shows on **both**, with the row it clashes with.

### What the client reads
Status shows the name, with a small info icon. Resting the mouse on it, or clicking it, opens what the error means and what to do. After a click it stays open. For a GSTIN or HSN, it also says what's wrong with that one, such as "A GSTIN has 15 characters. This one has 14." Where two amounts differ, it gives both. Figures, rates and row numbers are examples.

| Name | What it means | What to do |
|---|---|---|
| Supply type missing | 2B doesn't say if this purchase is under reverse charge, where the buyer pays the GST. | Pick Registered Persons if the bill has GST on it, or Reverse Charge if it doesn't |
| GSTIN missing | This row has no GSTIN, so the tool can't tell which supplier it's for. | Type the supplier's GSTIN |
| GSTIN invalid | A GSTIN has 15 characters: 2 digits for the state, the 10 of the PAN, and 3 more. | Correct it from the bill |
| Client's own GSTIN | This is the client's own GSTIN. A purchase needs the GSTIN of who sold it. | Type the supplier's GSTIN instead |
| Name missing | 1A needs the supplier's name, and this cell is blank. | Type the supplier's name |
| Name too long | 1A takes a name of up to 100 characters. This one is longer. | Use up to 100 characters |
| Document type missing | 2B doesn't say if this is an invoice, a credit note or a debit note. | Pick invoice, credit note or debit note |
| Number missing | This invoice has no number, or only zeros and symbols. | Type it from the bill |
| Number too long | An invoice number can have up to 16 characters. This one is longer. | Use up to 16 characters |
| Symbol in the number | This number has a symbol or a space that GST doesn't allow. | Use only letters, digits, / and - |
| Date missing | This invoice has no date. Its tax rate and financial year depend on it. | Type it from the bill, as dd-mm-yyyy |
| Date invalid | What's typed here isn't a real date. | Type it from the bill, as dd-mm-yyyy |
| Date before GST | GST began on 01-07-2017, so an invoice from before that can't be in a GST refund. | Correct the date from the bill, or leave the invoice out |
| Date in the future | This date hasn't come yet, so it can't be right. | Correct it from the bill |
| Date after the claim | This invoice is dated 01-04-2025, but the claim ends on 31-03-2025. | Correct the date from the bill, or leave the invoice out |
| HSN missing | The tool looked for this item's HSN in the register and the master, and found none. Or, if the master has one for that supplier: The tool couldn't get this item's HSN from the register. The master has only 640620 for this supplier, and it may be for another item. | Type it from the bill. Or: If the bill has 640620, click it. If not, type the one on the bill |
| Choose the HSN | The tool couldn't get this item's HSN from the register. The master has 2 HSNs for this supplier, so it can't tell which one is right. | Pick the one on the bill, or type another |
| HSN invalid | An HSN has 4, 6 or 8 digits, and nothing else. | Type 4, 6 or 8 digits |
| Rate missing | The tool couldn't get a rate for this item from the register, or work it out from the tax. | Type it from the bill |
| CGST % and SGST % differ | In the register, this item's CGST % and SGST % are different. They must be the same, such as 9% and 9%. | Type the total of both from the bill, such as 18 |
| Unusual rate 14.75% | The tax on this invoice is 14.75% of its value. There was no such GST rate on the invoice's date. The bill may have items at different rates, or an amount in it may be wrong. Or, if it isn't in the register: This invoice isn't in the purchase register, so the tool has only 2B's total. The tax is 14.75% of its value. There was no such GST rate on the invoice's date. The bill may have items at different rates, or an amount in it may be wrong. Or: This item is at 13%. There was no such GST rate on the invoice's date. | Check the bill. If it has items at different rates, click Add row and enter each one. If it has only one rate, type it. Or, if it can be [split by rates](#split-by-rates): Check the bill. If it has two rates and the same total as 2B, click Split by rates. If it has more, click Add row and enter each one. If it has only one rate, type it. Or: Check the bill, and type the rate on it |
| Category missing | The master has no category for this supplier and HSN yet, so the tool can't fill it. | Pick Inputs, or Capital Goods if it's a machine or other asset. Or: Pick Input Services, as an HSN that starts with 99 is a service |
| Wrong category | The category here is Input Services, but this HSN is for goods, not a service. Or: The category here is Inputs, but this HSN starts with 99, so it's a service. | Pick Inputs, or Capital Goods if it's a machine or other asset. Or: Pick Input Services |
| Inputs or Capital Goods? | The register has this item under Fixed Asset, which means Capital Goods. The master has it as Inputs. | Pick the right one |
| Value missing | This row has no taxable value. Without it, the tax can't be checked. | Type it from the bill |
| Tax is more than value | The tax is 100.02, which is more than the value, 100.00. | Correct them from the bill |
| Tax missing | This row has no IGST, CGST or SGST, so there's no ITC to claim on it. Or: This row has CGST but no SGST. A sale within a state has both. Or: This row has SGST but no CGST. A sale within a state has both. Or: This invoice is under reverse charge, and 2B has no tax on it, so there's no ITC to claim. | Type the tax from the bill, or leave the invoice out. Or: Leave the invoice out |
| IGST with CGST or SGST | This row has IGST along with CGST or SGST. A sale between states has only IGST, and a sale within a state has only CGST and SGST. | Remove the one that isn't on the bill |
| CGST and SGST differ | CGST is 4,500.00 and SGST is 4,501.01. Each is half of the tax, so they must be the same. | Correct them from the bill, or leave the invoice out |
| Tax doesn't match rate | At 12%, the tax on 50,000.00 should be 6,000.00. This row has 9,000.00. | Correct the rate, the value or the tax from the bill |
| Cess missing | 2B has 500.00 of cess on this invoice, but no row here has any. | Type it on the row of the item that has cess. If the bill has no cess, click 2B is wrong, use the bill's. Or: Type it on the row of the item that has cess |
| Amount invalid, with the column's name | This cell must have a rate, such as 18. Or: This cell must have a number, such as 1500.00. | Type numbers only |
| Amount too long | 1A takes amounts of up to 15 digits. This one is longer. | Correct it from the bill |
| Minus amount | 1A doesn't take minus amounts, even on a credit note. | Type it without the minus sign |
| Total tax is wrong | IGST, CGST, SGST and cess on this row add up to 9,000.00. This cell has 9,000.01. | Type 9,000.00 |
| 17(5) not answered | Under section 17(5), ITC can't be claimed on some purchases, such as cars, food and things for personal use. This HSN may be one of them. | Pick Yes if this ITC can't be claimed, No if it can, or Partially if only some of it can |
| Eligible for ITC missing | 1A needs to know if this ITC can be claimed, and this cell is blank. | Pick Yes, No or Partially |
| ITC availability unclear | 2B has a column, ITC Availability, that says Yes or No. For this invoice it says neither. | Pick Yes if this ITC can be claimed, or No if it can't |
| Eligible for ITC is wrong | Eligible for ITC is No, but 17(5) is No, so this ITC isn't blocked. Or: Eligible for ITC is Yes, but 2B says ITC isn't available. Or: Eligible for ITC is Yes, but 2B says this note doesn't reduce the ITC. Or: Eligible for ITC is Yes, but 2B says only some of this note's tax reduces the ITC. | Pick Yes. Or: Pick No. Or: Pick Partially |
| Eligible ITC missing | Eligible for ITC is Partially, so only some of the tax of 9,000.00 can be claimed. The tool can't tell how much. | Type the amount that can be claimed |
| Eligible ITC too high | This cell has 9,000.01, but the tax on this row is only 9,000.00. Or: Eligible for ITC is No, so nothing can be claimed. This cell has 0.01. | Type 9,000.00 or less. Or: Type 0 |
| 2B period invalid | 1A needs the month of the 2B this invoice came in. This cell is blank, or isn't a month. | Type it as mm-yyyy, such as 03-2025 |
| Entered more than once? | The register has invoice A/1 from this supplier 2 times, with different HSNs: 640620 and 6402. Each is 50,000.00, the same as 2B, so the invoice may be entered more than once. Or: The register's entries for invoice A/1 from this supplier add up to 1,00,000.00. That's 2 times 2B's 50,000.00, so the invoice may be entered more than once. | Check the bill, and pick the HSN on it. Or: Check the bill. If it was entered more than once, click Yes, use 2B's amounts. If not, correct the rows |
| Doesn't add up to 2B | The rows of this invoice add up to a value of 50,000.00 and tax of 9,000.00. 2B has a value of 50,200.00 and tax of 9,036.00. So the value is 200.00 less and the tax is 36.00 less. Or: The register has a value of 30,000.00 and tax of 5,400.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 20,000.00 less and the tax is 3,600.00 less. Or: This row has a value of 45,000.00 and tax of 8,100.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 5,000.00 less and the tax is 900.00 less. Or: This row has the same value and tax as 2B, but 2B has the tax as CGST and SGST. | Correct the amounts from the bill, or add the item that's missing. If this item isn't on the bill, click Remove this row. If the rows are the same as the bill, click 2B is wrong, use the bill's. Or: Check the bill. If 2B is right, click Use 2B's amounts. If the bill has the register's amounts, type them in this row. Or: Check the bill. If it has the amounts here, click 2B is wrong, use the bill's. If an item is missing, add it. If 2B is right, click Use 2B's amounts. Or: Correct it from the bill, or click Use 2B's amounts |
| More than 2B | This row has a value of 55,000.00 and tax of 9,900.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 5,000.00 more and the tax is 900.00 more. The refund is only for what's in 2B, so 1A can't have more. Or: The rows of this invoice add up to a value of 55,000.00 and tax of 9,900.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 5,000.00 more and the tax is 900.00 more. The refund is only for what's in 2B, so 1A can't have more. Or: The register has a value of 55,000.00 and tax of 9,900.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 5,000.00 more and the tax is 900.00 more. The refund is only for what's in 2B, so 1A can't have more. | Correct it from the bill. If the bill has more too, click Use 2B's amounts, and ask the supplier to correct their GSTR-1. Or: Correct the amounts from the bill. If this item isn't on the bill, click Remove this row. If the bill has more too, reduce the rows to 2B's amounts, and ask the supplier to correct their GSTR-1. Or: Click Use 2B's amounts, or leave the invoice out |
| Less than 2B | This row has a value of 8,000.00 and tax of 1,440.00. 2B has a value of 10,000.00 and tax of 1,800.00. So the value is 2,000.00 less and the tax is 360.00 less. A credit note reduces the ITC, so with less than 2B, 1A would claim too much. | Correct it from the bill, or click Use 2B's amounts |
| Not in 2B | Only invoices in 2B can be claimed. The 2B uploaded for this claim has none with this GSTIN and number. | Correct the GSTIN and number, or remove the row |
| Same invoice twice | The same invoice, with this GSTIN and number, is also in row 40. It can be claimed only once. Or: The same invoice, with this GSTIN and number, is also in the February 2025 claim. It can be claimed only once. | Leave one of them out. Or: Leave this one out |
| Same note number | This credit note has the same number as the debit note in row 40, from this supplier. Or: This credit note has the same number as the debit note in the May 2025 claim, from this supplier. | Correct the number that's wrong, or leave one of them out. Or: Correct this number, or leave this one out |
| Duplicate row | This row and row 40 have the same HSN, rate and category, so they must be one. | Add this row's amounts to that one, then remove this row |

| Note | What it means | What to do |
|---|---|---|
| Close match | 2B has this invoice as A/1. The register has B/9 from the same supplier, with the same date and amounts, so the tool took them as the same bill. | If they're two different bills, click Remove the match. If not, do nothing |
| Repeat removed | The register has invoice A/1 from this supplier 2 times, with the same items each time. They add up to 1,00,000.00, and 2B has 50,000.00, so the tool used it once. | Nothing to do here. Remove the extra entry from your books. Or: Nothing to do here. Remove the extra entries from your books |
| 2B's rate used | The tax is different in the register and in 2B. The register has 6,400.00, with items at 5% and 18%. 2B has 9,000.00, which is 18% on everything. 1A must match 2B, so the tool put 18% on every item. | Check the bill. If every item is at 18%, do nothing. If not, ask the supplier to correct their GSTR-1 |
| Bill's amounts used | 1A has a value of 45,000.00 and tax of 8,100.00. 2B has a value of 50,000.00 and tax of 9,000.00. So the value is 5,000.00 less and the tax is 900.00 less. You confirmed that 2B is wrong, so 1A has the bill's amounts. | Ask the supplier to correct their GSTR-1. If 2B is right, click Use 2B's amounts. Or: Ask the supplier to correct their GSTR-1. If 2B is right, correct the rows |
| Changed from 2B | Date is 04-03-2025 in 2B, and was changed here to 05-03-2025. Or: No./B/E No. is A/1 in 2B, and was changed here to A/2. 1 more detail was changed too. Or: Port Code is blank in 2B, and was changed here to X. | If that's right, do nothing. If not, click Put 2B's details back |

### Invoice not in the register
The client fills it **in the sheet itself**, and only what's needed:

| Field | Tool fills | Client types or picks |
|---|---|---|
| Supplier, number, date, value and taxes | From 2B | Nothing |
| HSN/SAC | From the master, if the supplier has only one | If blank |
| Tax Rate | Calculated from 2B | Only if it's blank or wrong |
| Category | SAC 99, or from the master | If blank |
| ITC Not Available u/s 17(5) | Saved answer, or No if the HSN isn't on either list | If it asks |

Then:
1. The tool rechecks the row by the same rules.
2. If it passes, a new supplier + HSN and its category are added to the **master**, and a new 17(5) answer to the client's **17(5) list**.
3. If it doesn't pass, the error stays on the cell and nothing is saved.

There's nothing to choose first. These are optional:
- **Add another register**, if many invoices are missing.
- **Add row**, if it has more than one HSN or rate. See [Editing and adding rows](#editing-and-adding-rows).
- **Leave out invoice**.

### How correcting works
- **In the cell:** type, or pick from the dropdown. Whenever an error offers values for a cell, such as HSNs, that cell has them in a dropdown too. Date and GSTR-2B Return Period can also be picked from a calendar.
- **Typed rate:** a rate the client types is accepted if value × rate equals the tax within ₹1, even if it isn't in the GST list.
- **Any cell:** see [Editing and adding rows](#editing-and-adding-rows).
- **Leave out invoice:** any invoice can be left out, and brought back later with **Bring back invoice**.
- **Category:** any row can be changed without changing the master, such as when one item is bought for a different use. Only that row changes. To change it everywhere, the client edits the master in the client box.
- **17(5):** any row can be changed, such as when the same item is used differently. That doesn't change the saved answer. CSR, personal use and gifts are marked **Yes** here, as the HSN can't show them.

### What is saved
Saved only **after the recheck**, when the entry has no error:

| Entry | Saved in | Also filled on |
|---|---|---|
| New supplier + HSN, with its category | The client's master | Other rows with the same supplier + HSN |
| 17(5) answer for an HSN the tool asked about | The client's 17(5) list | Other rows with the same HSN |

- The supplier's GSTIN and name come from the row.
- If the category is still blank, the HSN waits and isn't added to the master yet.
- If the master already has the supplier + HSN, changing the category on a row doesn't change the master.
- For Partially, only the answer is saved, not the amount.
- An HSN that's not on the built-in list is No, so it isn't added to the 17(5) list.

### After every change
- The rules run again at once on that invoice, and on every other row it affects: an invoice it clashes with, and rows filled with the same category or 17(5) answer.
- The whole claim is also checked when the review opens, if anything has changed since the last check: a row, the master, the 17(5) list, the files, another claim, or the day. It's always checked once more before the export.
- **Recheck**, at the top, does it for the whole claim at any time. It's for what changed elsewhere, such as in the master or the 17(5) list. It first fills blank categories and 17(5) answers that those lists have by now, and **Undo** takes that back. What the client typed stays. A blank HSN also stays, as the item may be another one of that supplier.
- If two rows of one invoice become the same (HSN, rate and category), the tool merges them and adds their amounts. If their 17(5) answers differ, it becomes Partially.

---

## Screen 5: Export

1. It can be opened from Review at any time, even with errors.
2. All the rules run once more.
3. The summary is shown, as one line each, with its result. Clicking a line opens it.
4. The JSON is created, only once no row has an error. Above 9,991 rows it's split into several files, keeping each invoice in one file. The reversals go only in the last file, and the others have 0, as the utility asks.

| # | Message | When | Client does |
|---|---|---|---|
| 1 | Errors still open | An error isn't cleared, or the last check finds one. **Create JSON** is off until then | Clicks **Correct 3 rows**, which opens Review with only those rows |
| 2 | Nothing to export | Every invoice was left out, or there are none | Goes back to Review or Upload |
| 3 | Reversals missing | The utility needs them, so the final JSON can't be created without them | Types them, or uploads each month's 3B |

| Line | Result |
|---|---|
| Inward | Equals 2B, or Correct 3 rows |
| Outward | Equals GSTR-1, or Correct 3 rows |
| 3B check | Agrees, or 2 differences. Only if a 3B is uploaded |
| Good to know | How many lists. Only if there's any |
| Reversals | Filled from 3B, Filled by you, or Missing |

A side with an error has no totals yet, but the other side does.

**Reversals:** if every month has its 3B, they're filled from it: 4(B)(1) and 4(B)(2), added up for all the months. The client can still change them. If any month has none, the client types them, or clicks **No reversals**.

**3B check:** the same one as on New claim, with one more column for 1A, which has a dash until no row has an error. See [3B check](#3b-check).

**Summary (only to read):**
- Totals, with invoices and debit notes added and credit notes subtracted
- Invoices left out by the client
- Rates changed to 2B's, with the old and new rate
- Close matches, with both invoice numbers
- Invoices entered more than once in the register and used once, with how many times
- Values changed from 2B, with the old and new value. This includes `"` and `/` taken out of a name
- In the register but not in 2B
- 2B dates the register doesn't cover, if a register was uploaded
- Rows in other 2B sheets, which aren't used, including any that amend a document in this claim
- Credit notes with a smaller ITC reduction, with the full tax and the amount used
- Unreadable cells counted as blank

---

## 3B check
Shows whether the month's GSTR-3B has the same totals. It's on two screens:

1. **New claim:** 3B against the **2B** and **GSTR-1**, as soon as they're uploaded. Each side shows once its file is there. The screen has one button, **4 differences** or **Agrees**, which opens the rest.
2. **Export:** 3B, the 2B or GSTR-1, and the **finished 1A** side by side, with whatever the client changed, added or left out. The difference is between 3B and 1A. Until no row has an error, 1A has a dash, and the difference is with 2B or GSTR-1.

| Line | In 3B | In 2B | In 1A | Difference |
|---|---|---|---|---|
| ITC on all other purchases | 50,000.00 | 50,000.00 | 48,000.00 | 2,000.00 more in 3B |

Here 3B and 2B agree, so the difference comes from a change in 1A.

| Side | Line | In 3B | Rows added up | Columns |
|---|---|---|---|---|
| Inward | ITC on all other purchases | 4(A)(5) | Without reverse charge, where 2B allows ITC | The four taxes |
| Inward | ITC claimed on reverse charge | 4(A)(3) | Under reverse charge, where 2B allows ITC | The four taxes |
| Inward | Taxable value under reverse charge | 3.1(d) | All under reverse charge | Taxable Value |
| Inward | Tax payable under reverse charge | 3.1(d) | All under reverse charge | The four taxes |
| Inward | ITC reversed under section 17(5) | 4(B)(1) | 1A's rows with Yes or Partially under 17(5). Only on Export, as it's known only then | The four taxes |
| Outward | Taxable value of sales | 3.1(a) | All of the sales the tool fills 1A from, without those at 0% | Taxable Value |
| Outward | Tax on sales | 3.1(a) | The same | The four taxes |

**Rules**
1. Credit notes are subtracted. If the client declared a smaller ITC reduction for one in 2B, the ITC lines use that amount.
2. Each tax is compared by itself, and agrees within ₹1. Clicking a line shows its taxes.
3. In a claim of several months, each month is compared with its own 3B. A row belongs to the month of its 2B or GSTR-1, not of its date. 1A has one B2C-Small for the whole claim, so what the client changed in it counts in the last month that has any.
4. A difference is never an error. It doesn't stop the client, and no row is changed to match 3B.
5. Uploading or removing a 3B doesn't fill 1A again.
6. 3B's PDF is read only if every row above is found in it. An amount is never guessed.

**Why they can correctly differ**

| Line | Reason |
|---|---|
| Reverse charge | 3B also has purchases from unregistered suppliers and import of services, which aren't in the 2B sheets the tool reads |
| ITC on all other purchases | ITC was claimed in another month, or ITC reversed earlier was claimed again, as 3B's 4(D)(1) shows. 3B also has SEZ bills and others that aren't Regular, which are in 2B but not in 1A |
| ITC reversed under section 17(5) | 4(B)(1) also has the reversals under rules 38, 42 and 43 |
| Sales | 3B also has advances, deemed exports, and corrections to an earlier month |

Imports and ISD, in 4(A)(1), (2) and (4), aren't compared. Nor are exports, SEZ, nil-rated, exempt and non-GST sales, in 3.1(b), (c) and (e), as 1A has no place for them.

| # | Error | When | Client does |
|---|---|---|---|
| 1 | Can't read | Scanned, damaged or locked | Uploads the PDF from the portal |
| 2 | Wrong file | It's another PDF | Uploads the 3B |
| 3 | Not filed | It has no ARN, so it's a draft | Files it, then uploads it |
| 4 | Not monthly | It's of a quarter | Uploads the 3B of one month |
| 5 | Another GSTIN | It isn't the client's | Uploads this client's 3B |
| 6 | Other month, Month gap | Its month isn't in the claim | Uploads the right month, changes From or To, or removes it |
| 7 | Uploaded twice | That month already has one | Removes one |

---

## Wording on the other screens
The wording on every screen except Review, which has [its own list](#what-the-client-reads). Names, months, GSTINs and numbers are examples.

| Screen | Name | Line |
|---|---|---|
| Any | Can't reach the tool | Check that its window is still open, then try again |
| Any | Changed by someone else | See the new value, then change it again |
| Any | Can't be done now | The claim has changed. Open it again |
| Any | Not found | Go back and open it again |
| Any | Something went wrong | Your saved work is safe. Try again |
| Any | File too big | Upload a file under 50 MB |
| Clients | Name missing | Type the GST name |
| Clients | GSTIN missing | Type all 15 characters |
| Clients | GSTIN invalid | It must look like 32AAAAA0001A1Z5 |
| Clients | GSTIN mistyped | Correct it from the GST certificate |
| Clients | Already added | Open Sample Exports from the list |
| Master | Can't read | Upload an Excel file without a password |
| Master | Columns missing | The file needs HSN and Category |
| Master | No rows in this file | Fill in its suppliers, then upload it again |
| Master | GSTIN missing | Type the supplier's GSTIN |
| Master | GSTIN invalid | Correct it from the bill |
| Master | Client's own GSTIN | Type the supplier's GSTIN instead |
| Master | HSN missing, HSN invalid | Type 4, 6 or 8 digits |
| Master | Category missing | Pick Inputs, or Capital Goods if it's a machine or other asset. For SAC 99: Pick Input Services, as an HSN that starts with 99 is a service |
| Master | Wrong category | Pick Input Services. For goods: Pick Inputs, or Capital Goods if it's a machine or other asset |
| Master | Two categories | Keep the row with the right category, and remove the others |
| Master, Add row | Already in the master | This supplier's HSN is there as Inputs. Change that row instead |
| 17(5) list | HSN missing, HSN invalid | Type 4, 6 or 8 digits |
| 17(5) list | Answer missing | Pick Yes if this ITC can't be claimed, No if it can, or Partially if only some of it can |
| 17(5) list | Already in the list | Change the answer in that row instead |
| Earlier claims | Month missing | Pick both months |
| Earlier claims | Months are reversed | The first month must come before the last |
| Earlier claims | Before GST | GST began in July 2017 |
| Earlier claims | Future month | This month hasn't come yet |
| Earlier claims | Already claimed | Pick other months, or check the February 2025 claim |
| New claim | Before GST | GST began in July 2017 |
| New claim | Future month | This month hasn't come yet |
| New claim | Already claimed | Remove this 2B, or check the November 2024 to January 2025 claim. For From and To: Pick other months, or check the November 2024 to January 2025 claim |
| New claim | Too early | A later month is filed, so this one can't be claimed |
| New claim | Other month | Change From or To, or remove this 2B |
| New claim | Month gap | Remove this 2B, and claim April 2025 separately |
| New claim | Date missing | Type the 3B due date |
| New claim | Time barred | It's more than 2 years since the 3B due date |
| New claim | Can't read | Upload an Excel file without a password |
| New claim | Wrong file | Upload the 2B or the purchase register |
| New claim | Sheet missing, Columns missing | Upload the full file. This one has no B2B sheet. For columns: The file needs GSTIN |
| New claim | 2B missing | Upload the 2B of March 2025 |
| New claim | Can't read, Wrong file | Upload the GSTR-3B PDF as downloaded from the portal |
| New claim | Not monthly | Upload the 3B of one month |
| New claim | Not filed | File this 3B on the portal, then upload it again |
| New claim | Uploaded twice (2B) | Remove one of the March 2025 files |
| New claim | Month unclear | Upload the 2B as downloaded from the portal |
| New claim | GSTIN unclear | Upload the 2B as downloaded from the portal |
| New claim | Another GSTIN | Upload this client's 2B. This one is for 29AAAAA0002A1Z5 |
| New claim | Wrong month | Upload the right 2B. This one has a bill of 05-04-2025 |
| New claim | Final 2B not ticked | Tick it, or upload the final 2B |
| New claim | Uploaded twice (register) | Remove one, so its items don't double |
| New claim | Client not ticked | Tick it, or remove the registers |
| Review, Add row | Not in 2B | Correct the GSTIN and number |
| Review, Add row | Left out | Bring this invoice back first |
| Export | Errors still open | Correct 3 rows in Review |
| Export | Nothing to export | Every inward invoice was left out. If there were none: The 2B has no invoices |
| Export | Reversals missing | Type all eight amounts, or click No reversals |
| Export | Reversal invalid | Type an amount, such as 1500.00 |

**In a sheet of the client box,** Status shows only the name, and resting the mouse on it, or clicking it, opens what it means and the line above. What these mean, besides [those of the review](#what-the-client-reads):

| Name | What it means |
|---|---|
| Two categories | This supplier and HSN are in the master more than once, with different categories. The tool can't tell which one to use. |
| HSN missing | This row has no HSN, so the tool can't tell what the item is. |
| Category missing | Every item needs one of three categories: Inputs, Input Services or Capital Goods. This cell has none of them. |
| Answer missing | Under section 17(5), ITC can't be claimed on some purchases, such as cars, food and things for personal use. The tool needs to know if this HSN is one of them. |
| Already in the list | Each HSN has one answer, and this one is already in another row. |
| Month missing | A claim needs both its first and its last month. |
| Months are reversed | The From month is later than the To month. |
| Before GST | Nothing can be claimed for a month before GST. |
| Future month | Only a month that has already come can be claimed. |
| Already claimed | February 2025 is already in the January 2025 to March 2025 claim, and a month can be claimed only once. |

---

## Later
- Clients who file quarterly.

## Still open
- B2B-CDNR may need Tally's credit/debit note registers.
- The matching has been tried on one month of real files. That register had no credit or debit notes, so matching them isn't tested yet.
