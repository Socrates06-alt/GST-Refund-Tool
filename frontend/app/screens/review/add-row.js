// The pop-up for a new row: one more item of an invoice that's in 2B, or in GSTR-1
import { AddBox, Fields, useTyped } from "../../add.js";
import { api } from "../../api.js";
import { html, useEffect, useRef, useState } from "../../lib.js";
import { sayProblem } from "../../parts.js";

/** The columns as boxes. In the pop-up they share its width, so they have none of their own. */
const asBoxes = (columns, looks) => columns.map(({ column, name, options }) => {
  const { placeholder, inputmode } = looks[column];
  return { name: column, label: name, placeholder, inputmode, options: options.length ? options : null };
});

/**
 * `to` is a row of the invoice the client had clicked, if any. The rest of its details come from
 * the portal's file. What the tool can work out is filled while the client types.
 */
export function AddRow({ path, side, columns, to, onAdd, onClose }) {
  const known = to.left_out || to.alone || !to.cells ? {} : Object.fromEntries(side.finds.map((name) => [name, to.cells[name]]));
  const { typed, type, now } = useTyped(known);
  const [filled, setFilled] = useState({ invoice: "", cells: {} });
  const asked = useRef(0);
  const row = () => ({ cells: now(), invoice_id: (!to.alone && to.invoice_id) || null });
  const fill = async () => {
    const mine = ++asked.current;
    try {
      const answer = await api.post(`${path}/rows/try`, row());
      if (mine === asked.current) setFilled(answer);
    } catch (problem) {
      sayProblem(problem);
    }
  };
  useEffect(() => { if (known.number) fill(); }, []);
  const typeIn = (name, text) => { type(name, text); return fill(); };
  const ofInvoice = asBoxes(columns.filter(({ column }) => side.finds.includes(column)), side.looks);
  const ofRow = asBoxes(columns.filter((one) => !one.of_invoice), side.looks);
  return html`
    <${AddBox} title="Add row" names=${[...ofInvoice, ...ofRow].map((one) => one.name)} wide onClose=${onClose} onAdd=${() => onAdd(row())}>
      ${(problem) => html`
        <div><${Fields} columns=${ofInvoice} values=${typed} problem=${problem} onType=${typeIn} />
          <div class="soft small" aria-live="polite">${filled.invoice}</div></div>
        <${Fields} columns=${ofRow} values=${{ ...typed, ...filled.cells }} problem=${problem} onType=${typeIn} />`}<//>`;
}
