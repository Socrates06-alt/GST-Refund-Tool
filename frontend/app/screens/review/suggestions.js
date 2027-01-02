// The pop-up with everything the tool suggests, and the invoices each one goes on
import { AddBox } from "../../add.js";
import { html, useRef, useState } from "../../lib.js";
import { Icon, Pop, Select } from "../../parts.js";
import { useHover } from "../../pop.js";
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

/** Why the HSN is missing, where the suggestion comes from, and what to do, as for an error in the review. */
function explainHsn({ title, why, offers }) {
  const [{ item, hsns }, ...others] = offers;
  const [it, these] = others.length ? ["them", "these"] : ["it", "this"];
  const notes = offers.every((one) => one.document_type.endsWith("Note"));
  const paper = item || !notes ? "bill" : "note";
  const missing = item
    ? hsns.length === 1 && `The register has no HSN for ${others.length ? `these ${offers.length} items` : item}. So the tool looked at the other items in the same stock group.`
    : `GSTR-1 doesn't give the HSN${notes ? " of a note" : ""}, and the register doesn't have ${it}. So the tool looked at what the same buyer bought in this claim.`;
  const filled = item ? `It's filled on every row of ${these} item${others.length ? "s" : ""}, and saved to the master.` : "It's filled only on the rows listed here.";
  return {
    text: title,
    sub: [missing, `${why}.`].filter(Boolean).join(" "),
    then: hsns.length > 1 ? `Pick the one on the ${paper}. Nothing is filled until you do. ${filled}` : `Check it with the ${paper}. If it's wrong, clear the tick, and type the right HSN in the review. ${filled}`,
  };
}

/** The same for a category. */
function explainCategory({ title, why, offers }) {
  const [it, these] = offers.length > 1 ? ["them", "these suppliers and HSNs"] : ["it", "this supplier and HSN"];
  return {
    text: title,
    sub: `The master has no category for ${these} yet. ${why}.`,
    then: `Check ${it} with the bill, and tick what's right. For the others, pick the category in the review. It's filled on every row of ${these}, and saved to the master.`,
  };
}

/**
 * What differs between the sides. `valuesOf` are those to fill, one or several to pick from. With
 * `ticked`, those with one are ticked at first. Otherwise the client ticks each, or a whole group.
 * `saves` tells if it goes to the master.
 */
const KINDS = {
  inward: {
    title: "Suggestions for missing categories", fills: "category", heads: ["Supplier", "HSN", "Suggested category"], ticked: false,
    valuesOf: (one) => [one.category], saves: () => true, explain: explainCategory,
    labelOf: (one) => `${one.supplier}, ${one.hsn}`, namesOf: (one) => [one.supplier, one.hsn],
    reminder: (n) => `From now on, ${n === 1 ? "this supplier's HSN gets its" : `these ${n} suppliers' HSNs get their`} category from the master every month, without asking again.`,
  },
  outward: {
    title: "Suggestions for missing HSNs", fills: "HSN", heads: ["HSN missing on", "Suggested HSN"], ticked: true,
    valuesOf: (one) => one.hsns, saves: (one) => Boolean(one.item), explain: explainHsn,
    labelOf: nameOf, namesOf: (one) => [nameOf(one)],
    reminder: (n) => `From now on, ${n === 1 ? "this item gets its" : `these ${n} items get their`} HSN from the master every month, without asking again.`,
  },
};

/** Those with the same value for the same reason go together, so the reason is said once. */
function groupsOf(offers, kind) {
  const groups = new Map();
  for (const one of offers) {
    const values = kind.valuesOf(one);
    const title = values.length > 1 ? `Choose the ${kind.fills}` : `Use ${values[0]}`;
    const key = `${title} ${one.why}`;
    if (!groups.has(key)) groups.set(key, { key, title, why: one.why, colour: values.length > 1 ? "red" : "", offers: [] }); // red, as in the review, if the client has to pick
    groups.get(key).offers.push(one);
  }
  return [...groups.values()];
}

/** `side` is "Inward" or "Outward", and `offers` are its suggestions. Nothing is filled until the client says so. */
export function Suggestions({ side, offers, onUse, onClose }) {
  const kind = KINDS[side.toLowerCase()];
  const { fills, valuesOf } = kind;
  const [picked, setPicked] = useState(() => Object.fromEntries(offers.filter((one) => kind.ticked && valuesOf(one).length === 1).map((one) => [one.key, valuesOf(one)[0]])));
  const pick = (key, value) => {
    const { [key]: _, ...others } = picked;
    setPicked(value ? { ...others, [key]: value } : others);
  };
  const tickAll = (its, on) => {
    const keys = its.map((one) => one.key);
    const others = Object.entries(picked).filter(([key]) => !keys.includes(key));
    setPicked(Object.fromEntries([...others, ...(on ? its.map((one) => [one.key, valuesOf(one)[0]]) : [])]));
  };
  const [open, setOpen] = useState(null); // whose explanation is open: { group, pill, hovered }
  const hover = useHover((pill) => setOpen({ group: pill.dataset.group, pill, hovered: true }), () => setOpen((now) => (now?.hovered ? null : now)));
  const explainOn = ({ currentTarget: pill }) => {
    hover.clicked(pill);
    setOpen(open?.pill === pill && !open.hovered ? null : { group: pill.dataset.group, pill }); // a second click closes it
  };
  const groups = groupsOf(offers, kind);
  const opened = open && groups.find((one) => one.key === open.group);
  const used = offers.filter((one) => picked[one.key]);
  const rows = used.reduce((sum, one) => sum + one.numbers.length, 0);
  const saved = used.filter(kind.saves).length; // they go to the master, so the client is reminded first
  const [fillButton, setFillButton] = useState(null); // while it asks
  const fill = (button) => (saved ? setFillButton(button) : onUse(picked, rows));
  const reminder = {
    text: "Fill and save to the master",
    sub: kind.reminder(saved),
    then: `If you find a mistake later, correct it in the client's master, under ${side}, and in the rows already filled.`,
    go: () => { setFillButton(null); onUse(picked, rows); },
  };
  const line = (one) => {
    const name = kind.labelOf(one);
    const [first, ...others] = kind.namesOf(one);
    const [only, ...more] = valuesOf(one);
    return html`
      <tr key=${one.key} class="offer">
        <td><label class="tick"><input type="checkbox" aria-label=${`Fill the ${fills} of ${name}`} checked=${Boolean(picked[one.key])} disabled=${more.length > 0 && !picked[one.key]}
          onChange=${(event) => pick(one.key, event.target.checked ? only : "")} /></label></td>
        <th scope="row">${first}</th>${others.map((text) => html`<td>${text}</td>`)}
        <td>${more.length ? html`<${Select} label=${`HSN/SAC for ${name}`} value=${picked[one.key] ?? ""} options=${valuesOf(one)} width="128px" shown onPick=${(hsn) => pick(one.key, hsn)} />` : only}</td>
        <td class="n">${one.numbers.length}</td>
        <td><${Numbers} numbers=${one.numbers} /></td>
      </tr>`;
  };
  return html`
    <${AddBox} title=${kind.title} action=${rows ? `Fill the ${fills} on ${count(rows, "row")}` : `Fill the ${fills}`} ready=${rows > 0} wide onClose=${onClose} onAdd=${fill}>
      ${() => html`
        <div class="scroll"><table class="t offers">
          <thead><tr><th scope="col">Fill</th>${kind.heads.map((head) => html`<th scope="col">${head}</th>`)}<th scope="col" class="n">Rows</th><th scope="col">Invoices</th></tr></thead>
          ${groups.map(({ key, title, colour, offers: its }) => {
            const ticked = its.filter((one) => picked[one.key]).length;
            return html`
            <tbody key=${key}>
              <tr class="why">${!kind.ticked && html`<td><label class="tick"><input type="checkbox" aria-label=${`Tick all ${its.length} under ${title}`} checked=${ticked === its.length}
                indeterminate=${ticked > 0 && ticked < its.length} onChange=${() => tickAll(its, ticked < its.length)} /></label></td>`}
              <th scope="rowgroup" colspan=${kind.heads.length + (kind.ticked ? 3 : 2)}><button type="button" class=${`pill ${colour}`} data-group=${key} aria-haspopup="true" aria-expanded=${open?.group === key}
                onPointerMove=${hover.over} onPointerLeave=${hover.leave} onClick=${explainOn}><span class=${`dot ${colour}`} aria-hidden="true" />${title}<${Icon} name="info" size="14" /></button></th></tr>
              ${its.map(line)}
            </tbody>`;
          })}</table></div>
        ${opened && html`<${Pop} key=${open.group} label=${`Why ${opened.title}`} anchor=${open.pill} beside hover=${open.hovered ? hover : null} onClose=${() => setOpen(null)}
          items=${[{ ...kind.explain(opened), dot: opened.colour || "grey", go: () => setOpen(null) }]} />`}
        ${fillButton && html`<${Pop} label="Before it's filled" anchor=${fillButton} onClose=${() => setFillButton(null)} items=${[reminder]} />`}`}<//>`;
}
