// The list under a row's Status: its errors and notes, each with what can be done about it

// Each choice the backend can offer: a line about it, and what it does
const CHOICES = {
  "Use 2B's amounts": { sub: "Puts back the value and taxes", go: (row, act, choice) => act.choose(choice, `${row.cells.number} equals 2B`) },
  "Yes, use 2B's amounts": { sub: "If not, add its other items with Add row", go: (row, act, choice) => act.choose(choice, `${row.cells.number} equals 2B`) },
  "Remove the match": { sub: "If it's a different invoice", go: (row, act, choice) => act.choose(choice, "Match removed") },
  "Put 2B's details back": { go: (row, act, choice) => act.choose(choice, "2B's details are back") },
  "Add row": { sub: "If the bill has more than one item", go: (row, act) => act.addRow() },
  "Remove this row": { go: (row, act) => act.remove() },
  "Leave out": { sub: "The whole invoice stays out of the 1A", go: (row, act) => act.leaveOut(true, `${row.cells.number} left out`) },
  "Bring back": { sub: "Put it back in the 1A", go: (row, act) => act.leaveOut(false, `${row.cells.number} brought back`) },
};

export function itemsOf(row, act) {
  const choices = (names) => names.map((name) => {
    const { sub, go } = CHOICES[name];
    return { text: name, sub, go: () => { act.close(); go(row, act, name); } };
  });
  const marks = (list, dot) => list.flatMap(({ name, line, field, options, choices: names }) => [
    { text: name, sub: line, dot, go: () => (field ? act.goTo(field) : act.close()) },
    ...options.map((option) => ({ text: `Use ${option}`, go: () => { act.close(); act.type(field, option); } })),
    ...choices(names),
  ]);
  if (row.left_out) return choices(row.choices);
  return [...marks(row.errors, "red"), ...marks(row.notes, "grey"), ...choices(row.choices)];
}
