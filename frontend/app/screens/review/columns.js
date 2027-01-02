// The columns of each side's sheet. Their names and dropdowns come from the backend.

// How each one looks
const text = (width, more) => ({ width: `${width}px`, ...more });
const amount = (width, more) => ({ width: `${width}px`, inputmode: "decimal", right: true, ...more });

const INWARD = {
  supply_type: text(346),
  gstin: text(172, { heading: "GSTIN of Supplier / Self GSTIN", headingWidth: "150px", placeholder: "GSTIN" }),
  name: text(190, { placeholder: "Name" }),
  document_type: text(186),
  number: text(150, { placeholder: "Number" }),
  port_code: text(84),
  date: text(142, { calendar: "day", heading: "Date (dd-mm-yyyy)", headingWidth: "90px", placeholder: "dd-mm-yyyy" }),
  hsn: text(126, { placeholder: "Type HSN", inputmode: "numeric" }),
  rate: amount(68),
  category: text(148, { heading: "Category of Inward Supplies", headingWidth: "130px" }),
  value: amount(118),
  igst: amount(112),
  cgst: amount(112),
  sgst: amount(112),
  cess: amount(96),
  total_tax: amount(112),
  blocked: text(118, { headingWidth: "118px" }),
  eligible: text(118),
  eligible_itc: amount(128),
  return_period: text(124, { calendar: "month", headingWidth: "120px", placeholder: "mm-yyyy" }),
};
const OUTWARD = { ...INWARD, supply_type: text(140, { headingWidth: "100px" }) };

/**
 * `bill` is always shown, to find the bill. `finds` is what Add row asks for, to find its invoice.
 * `file` is the portal's file, `joins` what rows that are joined have in common, `suggests` what
 * Suggestions fill, and `fills` where Recheck fills blank cells from.
 */
export const SIDES = {
  inward: {
    name: "Inward", looks: INWARD, bill: ["name", "number", "value"], finds: ["gstin", "number"],
    file: "2B", search: "Search supplier, invoice or HSN", joins: "HSN, rate and category", suggests: "Category", fills: "the master and 17(5) list",
  },
  outward: {
    name: "Outward", looks: OUTWARD, bill: ["number", "hsn", "value"], finds: ["document_type", "number"],
    file: "GSTR-1", search: "Search buyer, invoice or HSN", joins: "HSN and rate", suggests: "HSN", fills: "the master",
  },
};

/** Only those needed to correct the errors, after the ones that tell which bill it is. */
export const fewer = (columns, toCorrect, bill) => [
  ...bill.map((name) => columns.find(({ column }) => column === name)),
  ...columns.filter(({ column }) => toCorrect.includes(column) && !bill.includes(column)),
];
