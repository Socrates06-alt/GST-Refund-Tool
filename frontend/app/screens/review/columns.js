// The columns of the sheet. Their names and dropdowns come from the backend.
const WHICH_BILL = ["name", "number", "value"]; // always shown, to find the bill

/** Only those needed to correct the errors, after the ones that tell which bill it is. */
export const fewer = (columns, toCorrect) => [
  ...WHICH_BILL.map((name) => columns.find(({ column }) => column === name)),
  ...columns.filter(({ column }) => toCorrect.includes(column) && !WHICH_BILL.includes(column)),
];

// How each one looks
const text = (width, more) => ({ width: `${width}px`, ...more });
const amount = (width, more) => ({ width: `${width}px`, inputmode: "decimal", right: true, ...more });

export const LOOKS = {
  supply_type: text(346),
  gstin: text(172, { heading: "GSTIN of Supplier / Self GSTIN", headingWidth: "150px", placeholder: "GSTIN" }),
  name: text(190, { placeholder: "Name" }),
  document_type: text(186),
  number: text(150, { placeholder: "Number" }),
  port_code: text(84),
  date: text(142, { calendar: "day", heading: "Date (dd-mm-yyyy)", headingWidth: "90px", placeholder: "dd-mm-yyyy" }),
  hsn: text(112, { placeholder: "Type HSN", inputmode: "numeric" }),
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
