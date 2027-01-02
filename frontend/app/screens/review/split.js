// The pop-up that splits an invoice with two rates into two rows. The client enters no amounts
import { AddBox, Fields, useTyped } from "../../add.js";
import { api } from "../../api.js";
import { html, useEffect, useRef, useState } from "../../lib.js";
import { sayProblem } from "../../parts.js";

const ITEMS = ["1", "2"]; // the one with the lower rate first
const OF_ITEM = ["rate", "hsn", "category"];
const NAMES = ITEMS.flatMap((item) => OF_ITEM.map((name) => `${name}_${item}`));
const AMOUNTS = { value: "Taxable Value", igst: "IGST", cgst: "CGST", sgst: "SGST" };

/** `to` is the invoice's only row. `categories` are those to pick from. */
export function Split({ path, to, categories, onSplit, onClose }) {
  const { typed, type, now } = useTyped({});
  const [made, setMade] = useState(null); // what the backend fills, and what there is to pick from
  const asked = useRef(0);
  const sent = () => ({ seen: to.invoice_version, items: ITEMS.map((item) => Object.fromEntries(OF_ITEM.map((name) => [name, now()[`${name}_${item}`] ?? ""]))) });
  const fill = async () => {
    const mine = ++asked.current;
    try {
      const answer = await api.post(`${path}/invoices/${to.invoice_id}/split/try`, sent());
      if (mine === asked.current) setMade(answer);
    } catch (problem) {
      sayProblem(problem);
      if (problem.status) onClose(); // someone else may have changed it
    }
  };
  useEffect(() => { fill(); }, []);
  if (!made) return null;
  const typeIn = (name, text) => { type(name, text); return fill(); };
  const boxes = (item, n) => [
    { name: `rate_${item}`, label: n ? "Higher rate" : "Lower rate", options: made.rates[n].map((rate) => ({ value: rate, text: `${rate}%` })) },
    { name: `hsn_${item}`, label: "HSN/SAC", inputmode: "numeric",
      offered: made.hsns.length ? made.hsns.map(({ value, category }) => ({ text: value, sub: category, go: () => typeIn(`hsn_${item}`, value) })) : null },
    { name: `category_${item}`, label: "Category", options: categories },
  ];
  const shown = Object.keys(AMOUNTS).filter((name) => name in made.total);
  const line = (heading, cells, kind) => html`<tr class=${kind}><th scope="row">${heading}</th>${shown.map((name) => html`<td class="n">${cells[name] || "–"}</td>`)}</tr>`;
  return html`
    <${AddBox} title=${`Split ${to.cells.number} by rates`} action="Split" names=${NAMES} wide onClose=${onClose} onAdd=${() => onSplit(sent())}>
      ${(problem) => html`
        ${made.rows.map((row, n) => html`<div role="group" aria-label=${n ? "Higher rate" : "Lower rate"}>
          <${Fields} columns=${boxes(ITEMS[n], n)} problem=${problem} onType=${typeIn}
            values=${{ ...typed, ...Object.fromEntries(OF_ITEM.map((name) => [`${name}_${ITEMS[n]}`, row[name]])) }} /></div>`)}
        <table class="t amounts" aria-live="polite">
          <thead><tr><td /><${Heads} names=${shown} /></tr></thead>
          <tbody>
            ${made.rows.map((row, n) => line(row.rate ? `${row.rate}%` : n ? "Higher rate" : "Lower rate", row))}
            ${line("Total in 2B", made.total, "total")}
          </tbody>
        </table>`}<//>`;
}

const Heads = ({ names }) => names.map((name) => html`<th scope="col" class="n">${AMOUNTS[name]}</th>`);
