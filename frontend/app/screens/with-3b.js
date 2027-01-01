// The 3B check: GSTR-3B beside the portal's other files, and later beside 1A
import { html, useState } from "../lib.js";
import { Icon } from "../parts.js";
import { isZero, writeAmount } from "../write.js";

/** `months` are as the tool gives them. Nothing shows until a 3B is uploaded. */
export function With3b({ months }) {
  const shown = months.filter((one) => one.sides.length);
  const [opened, setOpened] = useState({}); // months and lines, by their key
  const toggle = (key, now) => setOpened({ ...opened, [key]: !now });
  if (!shown.length) return null;
  const line = (key, { name, row, in_3b: theirs, ours, agrees, heads }) => {
    const open = Boolean(opened[key]);
    const title = html`<span>${name} <span class="soft">${row}</span></span>`;
    return html`
      <tr key=${key}>
        <th scope="row">${heads.length ? html`<button type="button" class="opens" aria-expanded=${open} onClick=${() => toggle(key, open)}>${title}<${Icon} name="down" size="14" /></button>` : title}</th>
        <td class="n">${writeAmount(theirs)}</td><td class="n">${writeAmount(ours)}</td><td class="n"><${Result} theirs=${theirs} ours=${ours} agrees=${agrees} /></td>
      </tr>
      ${open && heads.map((head) => html`
        <tr key=${`${key} ${head.name}`} class="part"><th scope="row">${head.name}</th><td class="n">${writeAmount(head.in_3b)}</td><td class="n">${writeAmount(head.ours)}</td>
          <td class="n"><${Result} theirs=${head.in_3b} ours=${head.ours} agrees=${head.agrees} /></td></tr>`)}`;
  };
  return html`
    <section class="card check-3b" aria-label="3B check">
      <h2 data-tip="with-3b">3B check</h2>
      ${shown.map(({ month, sides }) => {
        const open = opened[month] ?? shown.length === 1;
        const differ = sides.flatMap((side) => side.lines).filter((one) => !one.agrees).length;
        return html`
          <div class="fold" key=${month}>
            <button type="button" aria-expanded=${open} onClick=${() => toggle(month, open)}><strong>${month}</strong>
              <span class=${differ ? "differs" : "agrees"}>${differ ? `${differ} ${differ === 1 ? "difference" : "differences"}` : "Agrees"}<${Icon} name="down" size="14" /></span></button>
            ${open && html`<div class="scroll"><table class="t" aria-label=${`3B check, ${month}`}>
              ${sides.map(({ side, compared_with: other, lines }) => html`
                <thead key=${side}><tr><th scope="col">${side}</th><th scope="col" class="n">In 3B</th><th scope="col" class="n">In ${other}</th><th scope="col" class="n">Difference</th></tr></thead>
                <tbody key=${`${side} lines`}>${lines.map((one) => line(`${month} ${one.name}`, one))}</tbody>`)}
            </table></div>`}
          </div>`;
      })}
    </section>`;
}

function Result({ theirs, ours, agrees }) {
  if (agrees) return html`<span class="agrees">Agrees</span>`;
  const more = paise(theirs) - paise(ours);
  // The same tax in all, but under other heads
  if (isZero(more)) return html`<span class="differs">Differs by tax</span>`;
  const [size, which] = more > 0n ? [more, "more"] : [-more, "less"];
  return html`<span class="differs">${writeAmount(`${size / 100n}.${String(size % 100n).padStart(2, "0")}`)} ${which} in 3B</span>`;
}

/** Exact, as amounts come as text with 2 decimals. */
const paise = (amount) => BigInt(String(amount).replace(".", ""));
