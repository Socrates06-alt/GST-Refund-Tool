// The pop-up with every HSN the tool suggests, and the invoices each one goes on
import { AddBox } from "../../add.js";
import { html, useState } from "../../lib.js";
import { Select } from "../../parts.js";
import { count } from "../../write.js";

const FEW = 6; // invoice numbers shown at first

/** Every invoice number. If there are many, the rest come with a click. */
function Numbers({ numbers }) {
  const [all, setAll] = useState(numbers.length <= FEW);
  const shown = [...new Set(numbers)].slice(0, all ? undefined : FEW);
  return html`${shown.join(", ")}${!all && html` <button type="button" class="b" onClick=${() => setAll(true)}>Show all ${numbers.length}</button>`}`;
}

/** What it's about: an item, or a document that isn't in the register. */
const nameOf = ({ item, document_type: kind, buyer }) => item || `${kind}${buyer ? ` to ${buyer}` : ""}`;

/** Those with the same HSN for the same reason go together, so the reason is said once. */
function groupsOf(offers) {
  const groups = new Map();
  for (const one of offers) {
    const title = one.hsns.length > 1 ? "Choose the HSN" : `Use ${one.hsns[0]}`;
    const key = `${title} ${one.why}`;
    if (!groups.has(key)) groups.set(key, { title, why: one.why, offers: [] });
    groups.get(key).offers.push(one);
  }
  return [...groups.values()];
}

/**
 * `offers` are the suggestions. Those with one HSN are ticked at first, and the client can clear
 * any. Where there are several, it's filled only once the client picks one.
 */
export function Suggestions({ offers, onUse, onClose }) {
  const [picked, setPicked] = useState(() => Object.fromEntries(offers.filter((one) => one.hsns.length === 1).map((one) => [one.key, one.hsns[0]])));
  const pick = (key, hsn) => {
    const { [key]: _, ...others } = picked;
    setPicked(hsn ? { ...others, [key]: hsn } : others);
  };
  const used = offers.filter((one) => picked[one.key]);
  const rows = used.reduce((sum, one) => sum + one.numbers.length, 0);
  const line = (one) => {
    const name = nameOf(one);
    const [only, ...more] = one.hsns;
    return html`
      <tr key=${one.key} class="offer">
        <td><label class="tick"><input type="checkbox" aria-label=${`Fill the HSN of ${name}`} checked=${Boolean(picked[one.key])} disabled=${more.length > 0 && !picked[one.key]}
          onChange=${(event) => pick(one.key, event.target.checked ? only : "")} /></label></td>
        <th scope="row">${name}</th>
        <td>${more.length ? html`<${Select} label=${`HSN/SAC for ${name}`} value=${picked[one.key] ?? ""} options=${one.hsns} width="128px" shown onPick=${(hsn) => pick(one.key, hsn)} />` : only}</td>
        <td class="n">${one.numbers.length}</td>
        <td><${Numbers} numbers=${one.numbers} /></td>
      </tr>`;
  };
  return html`
    <${AddBox} title="Suggestions for missing HSNs" action=${rows ? `Fill the HSN on ${count(rows, "row")}` : "Fill the HSN"} ready=${rows > 0} wide onClose=${onClose} onAdd=${() => onUse(picked, rows)}>
      ${() => html`
        <div class="scroll"><table class="t offers">
          <thead><tr><th scope="col">Fill</th><th scope="col">HSN missing on</th><th scope="col">Suggested HSN</th><th scope="col" class="n">Rows</th><th scope="col">Invoices</th></tr></thead>
          ${groupsOf(offers).map(({ title, why, offers: its }) => html`
            <tbody key=${title + why}>
              <tr class="why"><th scope="rowgroup" colspan="5">${title}<div class="soft">${why}</div></th></tr>
              ${its.map(line)}
            </tbody>`)}</table></div>`}<//>`;
}
