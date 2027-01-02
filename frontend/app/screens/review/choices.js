// What can be done about a row's errors and notes: the list under its Status, and the dropdowns in its cells
import { explained } from "../../parts.js";

/** A row of B2C-Small has no invoice, so it's called a row. */
const called = (row) => (row.alone ? `Row ${row.serial}` : row.cells.number);

// Each choice the backend can offer: what it does
const CHOICES = {
  "Use 2B's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals 2B`),
  "Yes, use 2B's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals 2B`),
  "2B is wrong, use the bill's": (row, act, choice) => act.choose(choice, `${called(row)} uses the bill's amounts`),
  "Use GSTR-1's amounts": (row, act, choice) => act.choose(choice, `${called(row)} equals GSTR-1`),
  "Remove the match": (row, act, choice) => act.choose(choice, "Match removed"),
  "Put 2B's details back": (row, act, choice) => act.choose(choice, "2B's details are back"),
  "Put GSTR-1's details back": (row, act, choice) => act.choose(choice, "GSTR-1's details are back"),
  "Split by rates": (row, act) => act.split(),
  "Add row": (row, act) => act.addRow(),
  "Remove this row": (row, act) => act.remove(),
  "Leave out invoice": (row, act) => act.leaveOut(true, `${called(row)} left out`),
  "Bring back invoice": (row, act) => act.leaveOut(false, `${called(row)} brought back`),
  "Leave out this row": (row, act) => act.leaveOutRow(true, `${called(row)} left out`),
  "Bring back this row": (row, act) => act.leaveOutRow(false, `${called(row)} brought back`),
};

/** Those of the whole invoice also say how many rows go with it. */
const labelOf = (name, rows) => (name.endsWith(" invoice") && rows > 1 ? `${name} (${rows === 2 ? "both" : `all ${rows}`} rows)` : name);

/** The values that one error or note offers for its cell. */
const optionsOf = (row, act, { field, options, suggested, pick }) => options.map(({ value, category }) => ({
  text: value === suggested ? `Use ${value}` : value, sub: category,
  go: () => { act.close(); if (pick) act.choose(pick, `${called(row)} equals 2B`, value); else act.type(field, value); },
}));

/** The same values for the cell itself. None if nothing is offered for this column. */
export function optionsFor(row, act, column) {
  const marks = row.left_out ? [] : [...row.errors, ...row.notes];
  const offered = marks.filter(({ field }) => field === column).flatMap((mark) => optionsOf(row, act, mark));
  return offered.length ? offered : null;
}

export function itemsOf(row, act) {
  const choices = (names) => names.map((name) => ({ text: labelOf(name, row.invoice_rows), go: () => { act.close(); CHOICES[name](row, act, name); } }));
  const marks = (list, dot) => list.map((mark) => ({
    ...explained(mark), dot, go: () => (mark.field ? act.goTo(mark.field) : act.close()),
    picks: [...optionsOf(row, act, mark), ...choices(mark.choices)],
  }));
  const ofRow = { picks: choices(row.choices) };
  return row.left_out ? [ofRow] : [...marks(row.errors, "red"), ...marks(row.notes, "grey"), ofRow];
}
