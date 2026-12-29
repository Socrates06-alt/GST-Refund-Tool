// The list under a row's Status: its errors and notes, each with what can be done about it
import { explained } from "../../parts.js";

// Each choice the backend can offer: what it does
const CHOICES = {
  "Use 2B's amounts": (row, act, choice) => act.choose(choice, `${row.cells.number} equals 2B`),
  "Yes, use 2B's amounts": (row, act, choice) => act.choose(choice, `${row.cells.number} equals 2B`),
  "Remove the match": (row, act, choice) => act.choose(choice, "Match removed"),
  "Put 2B's details back": (row, act, choice) => act.choose(choice, "2B's details are back"),
  "Add row": (row, act) => act.addRow(),
  "Remove this row": (row, act) => act.remove(),
  "Leave out": (row, act) => act.leaveOut(true, `${row.cells.number} left out`),
  "Bring back": (row, act) => act.leaveOut(false, `${row.cells.number} brought back`),
};

export function itemsOf(row, act) {
  const choices = (names) => names.map((name) => ({ text: name, go: () => { act.close(); CHOICES[name](row, act, name); } }));
  const marks = (list, dot) => list.flatMap(({ field, options, choices: names, ...mark }) => [
    { ...explained(mark), dot, go: () => (field ? act.goTo(field) : act.close()) },
    ...options.map((option) => ({ text: `Use ${option}`, go: () => { act.close(); act.type(field, option); } })),
    ...choices(names),
  ]);
  if (row.left_out) return choices(row.choices);
  return [...marks(row.errors, "red"), ...marks(row.notes, "grey"), ...choices(row.choices)];
}
