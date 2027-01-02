// The small pop-up below a cell: change the tax or the rate too, so that value, rate and tax agree
import { html, useLayoutEffect, useRef } from "../../lib.js";
import { Float } from "../../pop.js";

const GAP = 12; // kept between the cell and the edge of what's in view

/** `cell(column)` gives the cell on the screen, if it's there. `correction` is from the backend. */
export function Correction({ correction: { part, now, new: next, rate, cells }, cell, onUse, onClose }) {
  const box = useRef();
  const anchor = cells.map(cell).find(Boolean);
  useLayoutEffect(() => { if (anchor) bringIntoView(anchor); }, []);
  if (!anchor) return null;
  const isRate = part === "rate";
  const write = (value) => (isRate ? `${value}%` : value);
  return html`
    <${Float} box=${box} kind="correction" role="group" label=${`Change the ${part} too?`} anchor=${anchor} quiet onKeys=${() => false} onClose=${onClose}>
      <span class="dot amber" aria-hidden="true" />
      <div>
        <strong>Change the ${part} too?</strong>
        <dl>
          <div><dt>${isRate ? "Rate now" : "Tax now"}</dt><dd>${write(now)}</dd></div>
          <div><dt>${isRate ? "Rate for this tax" : `Tax at ${rate}%`}</dt><dd>${write(next)}</dd></div>
        </dl>
        <div class="both">
          <button type="button" class="b dark" onClick=${onUse}>Use ${write(next)}</button>
          <button type="button" class="b" onClick=${onClose}>Keep ${write(now)}</button>
        </div>
      </div>
    <//>`;
}

/** Scrolls the sheet sideways if the cell is out of view, or under the columns that stay. */
function bringIntoView(anchor) {
  const sheet = anchor.closest(".scroll");
  const at = anchor.getBoundingClientRect();
  const { left, right } = sheet.getBoundingClientRect();
  const status = anchor.closest("tr").children[1];
  const first = (getComputedStyle(status).position === "sticky" ? status.getBoundingClientRect().right : left) + GAP;
  if (at.left < first) sheet.scrollLeft -= first - at.left;
  else if (at.right > right - GAP) sheet.scrollLeft += at.right - right + GAP;
}
