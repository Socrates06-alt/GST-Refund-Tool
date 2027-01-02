// The 3B check: GSTR-3B beside the portal's other files and, on Export, 1A
import { PopUp } from "../add.js";
import { html, useState } from "../lib.js";
import { Icon } from "../parts.js";
import { count, isZero, writeAmount } from "../write.js";

/** The months that have a 3B and something to compare it with. */
export const compared = (months) => months.filter((one) => one.sides.length);

const differing = (months) => months.flatMap(({ sides }) => sides.flatMap((side) => side.lines)).filter((one) => !one.agrees).length;

/** How many lines differ, in words. */
export function Differences({ months }) {
  const differ = differing(months);
  return html`<span class=${differ ? "differs" : "agrees"}>${differ ? count(differ, "difference") : "Agrees"}</span>`;
}

/** On the Files screen: a button with how many differ, which opens the rest. `months` are those compared. */
export function With3b({ months }) {
  const [open, setOpen] = useState(false);
  const differ = differing(months);
  const result = differ ? count(differ, "difference") : "Agrees";
  return html`
    <button type="button" class="file opener" data-tip="with-3b" aria-label=${`3B check, ${result}`} onClick=${() => setOpen(true)}><span class=${`dot ${differ ? "red" : "green"}`} /><span>${result}</span><${Icon} name="open" size="14" /></button>
    ${open && html`<${PopUp} title="3B check" wide onClose=${() => setOpen(false)}><div class="check-3b"><${Months} months=${months} /></div><//>`}`;
}

/** An amount, or a dash if it isn't known. */
const Amount = ({ of }) => html`<td class="n">${of === null ? html`<span class="soft" title="Not known">–</span>` : writeAmount(of)}</td>`;

/** Each month is a line that opens. `with1a` adds a column for 1A. `alone`: a single month needs no line, as what it's in says the same. */
export function Months({ months: shown, with1a = false, alone = false }) {
  const [opened, setOpened] = useState({}); // months and lines, by their key
  const toggle = (key, now) => setOpened({ ...opened, [key]: !now });
  const amounts = ({ in_3b: theirs, in_file: filed, in_1a: ours, agrees }) => html`
    <${Amount} of=${theirs} /><${Amount} of=${filed} />${with1a && html`<${Amount} of=${ours} />`}
    <td class="n"><${Result} theirs=${theirs} ours=${ours ?? filed} agrees=${agrees} /></td>`;
  const line = (key, { name, row, heads, ...found }) => {
    const open = Boolean(opened[key]);
    const title = html`<span>${name} <span class="soft">${row}</span></span>`;
    return html`
      <tr key=${key}>
        <th scope="row">${heads.length ? html`<button type="button" class="opens" aria-expanded=${open} onClick=${() => toggle(key, open)}>${title}<${Icon} name="down" size="14" /></button>` : title}</th>
        ${amounts(found)}
      </tr>
      ${open && heads.map((head) => html`
        <tr key=${`${key} ${head.name}`} class="part"><th scope="row">${head.name}</th>${amounts(head)}</tr>`)}`;
  };
  const table = ({ month, sides }) => html`
    <div class="scroll"><table class="t" aria-label=${`3B check, ${month}`}>
      ${sides.map(({ side, file, lines }) => html`
        <thead key=${side}><tr><th scope="col">${side}</th><th scope="col" class="n">In 3B</th><th scope="col" class="n">In ${file}</th>${with1a && html`<th scope="col" class="n">In 1A</th>`}<th scope="col" class="n">Difference</th></tr></thead>
        <tbody key=${`${side} lines`}>${lines.map((one) => line(`${month} ${one.name}`, one))}</tbody>`)}
    </table></div>`;
  if (alone && shown.length === 1) return table(shown[0]);
  return shown.map((one) => {
    const open = opened[one.month] ?? shown.length === 1;
    return html`
      <div class="fold" key=${one.month}>
        <button type="button" aria-expanded=${open} onClick=${() => toggle(one.month, open)}><strong>${one.month}</strong>
          <span><${Differences} months=${[one]} /><${Icon} name="down" size="14" /></span></button>
        ${open && table(one)}
      </div>`;
  });
}

function Result({ theirs, ours, agrees }) {
  if (agrees) return html`<span class="agrees">Agrees</span>`;
  const more = paise(theirs) - paise(ours);
  // The same tax in all, but under other heads
  if (isZero(more)) return html`<span class="differs">Differs by tax</span>`;
  const [size, which] = more > 0n ? [more, "more"] : [-more, "less"];
  return html`<span class="differs">${writeAmount(`${size / 100n}.${String(size % 100n).padStart(2, "0")}`)} ${which} in\u00a03B</span>`;
}

/** Exact, as amounts come as text with 2 decimals. */
const paise = (amount) => BigInt(String(amount).replace(".", ""));
