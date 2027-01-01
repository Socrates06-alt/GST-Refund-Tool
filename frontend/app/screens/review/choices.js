// The list under a row's Status: its errors and notes, each with what can be done about it
import { explained } from "../../parts.js";

/** A row of B2C-Small has no invoice, so it's called a row. */
const called = (row) => (row.alone ? `Row ${row.serial}` : row.cells.number);

// Each choice the backend can offer: what it does
const CHOICES = {
  "Use 2B's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals 2B`),
  "Yes, use 2B's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals 2B`),
  "Use GSTR-1's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals GSTR-1`),
  "Remove the match": (row, act, choice) => act.choose(choice, "Match removed"),
  "Put 2B's details back": (row, act, choice) => act.choose(choice, "2B's details are back"),
  "Put GSTR-1's details back": (row, act, choice) => act.choose(choice, "GSTR-1's details are back"),
  "Add row": (row, act) => act.addRow(),
  "Remove this row": (row, act) => act.remove(),
  "Leave out invoice": (row, act) => act.leaveOut(true, `${called(row)} left out`),
  "Bring back invoice": (row, act) => act.leaveOut(false, `${called(row)} brought back`),
  "Leave out this row": (row, act) => act.leaveOutRow(true, `${called(row)} left out`),
  "Bring back this row": (row, act) => act.leaveOutRow(false, `${called(row)} brought back`),
};

/** Those of the whole invoice also say how many rows go with it. */
const labelOf = (name, rows) => (name.endsWith(" invoice") && rows > 1 ? `${name} (${rows === 2 ? "both" : `all ${rows}`} rows)` : name);

export function itemsOf(row, act) {
  const choices = (names) => names.map((name) => ({ text: labelOf(name, row.invoice_rows), go: () => { act.close(); CHOICES[name](row, act, name); } }));
  const marks = (list, dot) => list.map(({ field, options, suggested, pick, choices: names, ...mark }) => ({
    ...explained(mark), dot, go: () => (field ? act.goTo(field) : act.close()),
    picks: [
      ...options.map(({ value, category }) => ({
        text: value === suggested ? `Use ${value}` : value, sub: category,
        go: () => { act.close(); if (pick) act.choose(pick, `${called(row)} equals 2B`, value); else act.type(field, value); },
      })),
      ...choices(names),
    ],
  }));
  const ofRow = { picks: choices(row.choices) };
  return row.left_out ? [ofRow] : [...marks(row.errors, "red"), ...marks(row.notes, "grey"), ofRow];
}
