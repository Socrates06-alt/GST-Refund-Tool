// The pop-up with every HSN the tool suggests, and the invoices each one goes on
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
function explain({ title, why, offers }) {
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

/** Those with the same HSN for the same reason go together, so the reason is said once. */
function groupsOf(offers) {
  const groups = new Map();
  for (const one of offers) {
    const title = one.hsns.length > 1 ? "Choose the HSN" : `Use ${one.hsns[0]}`;
    const key = `${title} ${one.why}`;
    if (!groups.has(key)) groups.set(key, { key, title, why: one.why, offers: [] });
    groups.get(key).offers.push(one);
  }
  return [...groups.values()];
}

/** Red, as in the review, if the client has to pick. */
const colourOf = ([{ hsns }]) => (hsns.length > 1 ? "red" : "");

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
  const [open, setOpen] = useState(null); // whose explanation is open: { group, pill, hovered }
  const hover = useHover((pill) => setOpen({ group: pill.dataset.group, pill, hovered: true }), () => setOpen((now) => (now?.hovered ? null : now)));
  const explainOn = ({ currentTarget: pill }) => {
    hover.clicked(pill);
    setOpen(open?.pill === pill && !open.hovered ? null : { group: pill.dataset.group, pill }); // a second click closes it
  };
  const groups = groupsOf(offers);
  const opened = open && groups.find((one) => one.key === open.group);
  const used = offers.filter((one) => picked[one.key]);
  const rows = used.reduce((sum, one) => sum + one.numbers.length, 0);
  const items = used.filter((one) => one.item).length; // their HSNs go to the master, so the client is reminded first
  const [fillButton, setFillButton] = useState(null); // while it asks
  const fill = (button) => (items ? setFillButton(button) : onUse(picked, rows));
  const reminder = {
    text: "Fill and save to the master",
    sub: `From now on, ${items === 1 ? "this item gets its" : `these ${items} items get their`} HSN from the master every month, without asking again.`,
    then: "If you find a mistake later, correct it in the client's master, under Outward, and in the rows already filled.",
    go: () => { setFillButton(null); onUse(picked, rows); },
  };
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
    <${AddBox} title="Suggestions for missing HSNs" action=${rows ? `Fill the HSN on ${count(rows, "row")}` : "Fill the HSN"} ready=${rows > 0} wide onClose=${onClose} onAdd=${fill}>
      ${() => html`
        <div class="scroll"><table class="t offers">
          <thead><tr><th scope="col">Fill</th><th scope="col">HSN missing on</th><th scope="col">Suggested HSN</th><th scope="col" class="n">Rows</th><th scope="col">Invoices</th></tr></thead>
          ${groups.map(({ key, title, offers: its }) => html`
            <tbody key=${key}>
              <tr class="why"><th scope="rowgroup" colspan="5"><button type="button" class=${`pill ${colourOf(its)}`} data-group=${key} aria-haspopup="true" aria-expanded=${open?.group === key}
                onPointerMove=${hover.over} onPointerLeave=${hover.leave} onClick=${explainOn}><span class=${`dot ${colourOf(its)}`} aria-hidden="true" />${title}<${Icon} name="info" size="14" /></button></th></tr>
              ${its.map(line)}
            </tbody>`)}</table></div>
        ${opened && html`<${Pop} key=${open.group} label=${`Why ${opened.title}`} anchor=${open.pill} beside hover=${open.hovered ? hover : null} onClose=${() => setOpen(null)}
          items=${[{ ...explain(opened), dot: colourOf(opened.offers) || "grey", go: () => setOpen(null) }]} />`}
        ${fillButton && html`<${Pop} label="Before it's filled" anchor=${fillButton} onClose=${() => setFillButton(null)} items=${[reminder, { text: "Go back", go: () => setFillButton(null) }]} />`}`}<//>`;
}
