// The pop-up for a new row: one more item of an invoice that's in 2B
import { AddBox, Fields, useTyped } from "../../add.js";
import { api } from "../../api.js";
import { html, useEffect, useRef, useState } from "../../lib.js";
import { sayProblem } from "../../parts.js";
import { LOOKS } from "./columns.js";

/** The columns as boxes. In the pop-up they share its width, so they have none of their own. */
const asBoxes = (columns) => columns.map(({ column, name, options }) => {
  const { placeholder, inputmode } = LOOKS[column];
  return { name: column, label: name, placeholder, inputmode, options: options.length ? options : null };
});

/**
 * `to` is a row of the invoice the client had clicked, if any. The rest of its details come from
 * 2B. What the tool can work out is filled while the client types.
 */
export function AddRow({ path, columns, to, onAdd, onClose }) {
  const known = to.left_out || !to.cells ? {} : { gstin: to.cells.gstin, number: to.cells.number };
  const { typed, type, now } = useTyped(known);
  const [filled, setFilled] = useState({ invoice: "", cells: {} });
  const asked = useRef(0);
  const row = () => ({ cells: now(), invoice_id: to.invoice_id ?? null });
  const fill = async () => {
    const mine = ++asked.current;
    try {
      const answer = await api.post(`${path}/rows/try`, row());
      if (mine === asked.current) setFilled(answer);
    } catch (problem) {
      sayProblem(problem);
    }
  };
  useEffect(() => { if (known.gstin) fill(); }, []);
  const typeIn = (name, text) => { type(name, text); return fill(); };
  const ofInvoice = asBoxes(columns.filter(({ column }) => column === "gstin" || column === "number"));
  const ofRow = asBoxes(columns.filter((one) => !one.of_invoice));
  return html`
    <${AddBox} title="Add row" names=${[...ofInvoice, ...ofRow].map((one) => one.name)} wide onClose=${onClose} onAdd=${() => onAdd(row())}>
      ${(problem) => html`
        <div><${Fields} columns=${ofInvoice} values=${typed} problem=${problem} onType=${typeIn} />
          <div class="soft small" aria-live="polite">${filled.invoice}</div></div>
        <${Fields} columns=${ofRow} values=${{ ...typed, ...filled.cells }} problem=${problem} onType=${typeIn} />`}<//>`;
}
