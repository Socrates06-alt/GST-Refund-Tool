// Screen 5: Export
import { api, Problem } from "../api.js";
import { html, useState } from "../lib.js";
import { ErrorLine, Icon, NoScreen, Top, say, sayProblem, useLoaded } from "../parts.js";
import { places } from "../places.js";
import { count, isZero, writeAmount } from "../write.js";
import { Opened, pathOf } from "./claim.js";
import { ofInward, ofOutward } from "./good-to-know.js";
import { compared, Differences, Hsns, Months } from "./with-3b.js";

// Each side of 1A: the portal's file it must equal, and where the summary has that file's totals
const SIDES = {
  inward: { name: "Inward", file: "2B", whole: "in_2b", lists: ofInward },
  outward: { name: "Outward", file: "GSTR-1", whole: "in_gstr1", lists: ofOutward },
};
const HEADS = { value: "Taxable Value", igst: "Integrated Tax", cgst: "Central Tax", sgst: "State/UT Tax", cess: "Cess" };
// The two reversal lines of the utility, and its columns
const REVERSALS = { rvslCGST: "Rules 38, 42 and 43, and section 17(5)", rvslOthr: "Others" };
const REVERSAL_HEADS = { tolIGST: "Integrated Tax", tolCGST: "Central Tax", tolSGST: "State/UT Tax", tolCess: "Cess" };
const FIELDS = Object.keys(REVERSALS).flatMap((line) => Object.keys(REVERSAL_HEADS).map((head) => `${line}.${head}`));

const typedBefore = new Map(); // the reversals typed, by claim, so going back to the review doesn't lose them

export const Export = ({ client, claim }) => html`
  <${Opened} client=${client} claim=${claim} step="Export">${(about) => html`<${Checked} client=${client} ...${about} />`}<//>`;

function Checked({ path, ...more }) {
  const files = useLoaded(() => api.get(`${path}/export/files`), []);
  const summary = useLoaded(() => api.get(`${path}/export/summary`), []);
  if (files.problem) return html`<${NoScreen} problem=${files.problem} />`;
  if (!files.value || !(summary.value || summary.problem)) return html`<div class="page narrow" />`;
  return html`<${Summary} path=${path} files=${files.value} summary=${summary.value} problem=${summary.problem} ...${more} />`;
}

function Summary({ client, path, about, claim, files: before, summary, problem }) {
  const [files, setFiles] = useState(before);
  const from3b = summary?.reversals;
  const mine = `${path} ${JSON.stringify(from3b)}`; // a 3B uploaded since counts more than what was typed
  const [typed, setTyped] = useState(typedBefore.get(mine) ?? from3b ?? {});
  const type = (next) => { typedBefore.set(mine, next); setTyped(next); };
  const [refused, setRefused] = useState(null);
  const [step, setStep] = useState("");
  const done = files.length > 0;

  const download = (list) => {
    for (const file of list) {
      const link = document.createElement("a");
      Object.assign(link, { href: `api${path}/export/files/${file.id}`, download: file.name });
      link.click();
    }
    say(list.length === 1 ? `${list[0].name} is saved` : `${list.length} files are saved`);
  };
  const create = async () => {
    setRefused(null);
    setStep("Creating the JSON");
    try {
      const job = await api.post(`${path}/export/files`, { seen: claim.version, reversals: typed });
      await api.finish(path, job, (now) => now && setStep(now));
      const made = await api.get(`${path}/export/files`);
      setFiles(made);
      download(made);
    } catch (error) {
      if (error instanceof Problem && error.status === 422) setRefused(error);
      else sayProblem(error);
    }
    setStep("");
  };

  const state = done ? "JSON created. The claim is now " + (claim.status === "Filed" ? "Filed" : "Exported") : step ? `${step}…` : "";
  const months = compared(summary?.with_3b ?? []);
  const noticed = Object.entries(SIDES).map(([key, { name, lists }]) => ({ name, lists: summary?.[key] ? lists(summary[key]) : [] })).filter((side) => side.lists.length);
  const ready = summary?.inward && summary.outward;
  const wrong = refused?.errors.filter((error) => !FIELDS.includes(error.field)) ?? [];
  return html`
    <div class="page narrow">
      <${Top} title=${`Export ${claim.title}`} path=${[...pathOf(client, about), ...(done ? [] : [[claim.title, places.review(client, claim.id)]])]} here=${done ? `${claim.title} / Export` : "Export"} step="Export" unfinished=${summary && !ready ? ["Review"] : []}
        links=${places.steps(client, claim.id)} />
      <main class="stack">
        ${problem && html`<section class="card empty wrong">${problem.errors.map(({ name, line }) => html`<div><strong>${name}</strong>${line}</div>`)}</section>`}
        ${summary && html`
          <section class="card folds" aria-label="Summary">
            ${Object.entries(SIDES).map(([key, side]) => (summary[key]
              ? html`<${Fold} key=${key} name=${side.name} tip="totals" result=${html`<span class="agrees"><${Icon} name="tick" />Equals ${side.file}</span>`}><${Totals} side=${side} summary=${summary[key]} /><//>`
              : html`<a key=${key} class="to-correct" data-tip="to-correct" href=${places.toCorrect(client, claim.id, key)}><strong>${side.name}</strong><span class="differs">Correct ${count(summary.to_correct[key], "row")}<${Icon} name="next" size="14" /></span></a>`))}
            ${months.length > 0 && html`<${Fold} name="3B check" tip="with-3b" result=${html`<${Differences} months=${months} />`}><div class="check-3b"><${Months} months=${months} with1a alone /></div><//>`}
            ${summary.hsns.length > 0 && html`<${Fold} name="HSN check" tip="hsn-check" result=${html`<${Differences} lines=${summary.hsns} />`}><div class="check-3b hsns"><${Hsns} lines=${summary.hsns} linkTo=${done ? null : (hsn) => (hsn ? places.withHsn(client, claim.id, hsn) : places.toCorrect(client, claim.id, "outward"))} /></div><//>`}
            ${noticed.length > 0 && html`<${Fold} name="Good to know" tip="good-to-know" result=${noticed.reduce((sum, { lists }) => sum + lists.length, 0)}><${GoodToKnow} found=${noticed} /><//>`}
            ${!done && html`<${Reversals} from3b=${from3b} typed=${typed} refused=${refused} onType=${type} disabled=${Boolean(step)} />`}
          </section>`}
      </main>
      ${wrong.map((error) => html`<${ErrorLine} error=${error} />`)}
      <div class="bar">
        <span aria-live="polite" style=${{ color: done ? "var(--green)" : "var(--body)" }}>${state}</span>
        <div class="group">${done
          ? html`<button type="button" class="b" onClick=${() => download(files)}><${Icon} name="download" />Download again</button><a class="b dark" href=${places.client(client)}>Done</a>`
          : html`<a class="b" href=${places.review(client, claim.id)}><${Icon} name="back" />Back to review</a>
            <button type="button" class="b dark" data-tip="create-json" disabled=${!ready || Boolean(step)} onClick=${create}><${Icon} name="download" />Create JSON</button>`}</div>
      </div>
    </div>`;
}

/** A line with its result, which opens to show the rest. */
function Fold({ name, tip, result, start = false, children }) {
  const [open, setOpen] = useState(start);
  return html`
    <div class="fold" role="group" aria-label=${name}>
      <button type="button" data-tip=${tip} aria-expanded=${open} onClick=${() => setOpen(!open)}><strong>${name}</strong><span>${result}<${Icon} name="down" size="14" /></span></button>
      ${open && children}
    </div>`;
}

function Totals({ side, summary }) {
  const { added, credit_notes: credit, in_1a: net, [side.whole]: whole, left_out_total: left, changed_total: changed } = summary;
  const heads = Object.keys(HEADS).filter((head) => head !== "cess" || !isZero(net.cess) || !isZero(credit.totals.cess));
  const line = (name, documents, totals, kind = "") => html`
    <tr class=${kind}><th scope="row">${name}</th><td class="n">${documents ?? ""}</td>${heads.map((head) => html`<td class="n">${writeAmount(totals[head])}</td>`)}</tr>`;
  const differs = (totals) => Object.values(totals).some((amount) => !isZero(amount));
  const same = !differs(left) && !differs(changed);
  return html`
    <div class="totals" aria-label=${`${side.name} totals`} role="group">
      <div class="scroll"><table class="t" style="min-width: 640px">
        <thead><tr><td /><th scope="col" class="n">Documents</th>${heads.map((head) => html`<th scope="col" class="n">${HEADS[head]}</th>`)}</tr></thead>
        <tbody>
          ${line("Invoices and debit notes", added.documents, added.totals)}
          ${line("Credit notes", credit.documents, credit.totals)}
          ${line("Net", summary.invoices, net, "total")}
          ${!same && line(`In ${side.file}`, null, whole)}
          ${differs(left) && line("Left out by you", null, left)}
          ${differs(changed) && line(`Changed from ${side.file}`, null, changed)}
        </tbody>
      </table></div>
      <p class="settled">${`${same ? "" : `Equals ${side.file}, with what was left out and changed. `}Total tax ${writeAmount(net.total_tax)}${summary.eligible_itc === undefined ? "" : `, eligible ITC ${writeAmount(summary.eligible_itc)}`}`}</p>
    </div>`;
}

function GoodToKnow({ found }) {
  const [open, setOpen] = useState(null);
  const line = (side, { title, number, lines }) => {
    const mine = `${side}, ${title}`;
    return html`
      <div class="fold" key=${mine}>
        <button type="button" aria-expanded=${open === mine} onClick=${() => setOpen(open === mine ? null : mine)}><span>${title}</span><span>${number}<${Icon} name="down" size="14" /></span></button>
        ${open === mine && html`<ul>${lines.map((one) => html`<li>${one}</li>`)}</ul>`}
      </div>`;
  };
  return html`
    <div class="noticed">
      ${found.map(({ name, lists }) => html`<div class="side" role="group" aria-label=${`Good to know, ${name}`} key=${name}><div class="line">${name}</div>${lists.map((one) => line(name, one))}</div>`)}
    </div>`;
}

/** Filled from the 3Bs if every month has one. They can still be changed. */
function Reversals({ from3b, typed, refused, onType, disabled }) {
  const error = refused?.errors.find((one) => FIELDS.includes(one.field));
  const missing = FIELDS.some((field) => !typed[field]?.trim());
  const read = from3b && FIELDS.every((field) => typed[field] === from3b[field]);
  const result = missing ? html`<span class="differs">Missing</span>` : html`<span class="agrees"><${Icon} name="tick" />${read ? "Filled from 3B" : "Filled by you"}</span>`;
  return html`
    <${Fold} name="Reversals" tip="reversals-read" result=${result} start=${!from3b}>
      <div class="reversed">
        <div class="scroll"><div class="reversals">
          <span />${Object.values(REVERSAL_HEADS).map((head) => html`<span class="line right" style="padding-right: 17px">${head}</span>`)}
          ${Object.entries(REVERSALS).map(([group, name]) => html`<span>${name}</span>${Object.entries(REVERSAL_HEADS).map(([head, label]) => {
            const field = `${group}.${head}`;
            return html`<input class=${`f${refused?.of(field) ? " bad" : ""}`} inputmode="decimal" autocomplete="off" aria-label=${`${name}, ${label}`} disabled=${disabled}
              value=${typed[field] ?? ""} onInput=${(event) => onType({ ...typed, [field]: event.target.value })} />`;
          })}`)}
        </div></div>
        ${!from3b && html`<button type="button" class="b" data-tip="reversals" disabled=${disabled} onClick=${() => onType(Object.fromEntries(FIELDS.map((field) => [field, "0"])))}>No reversals</button>`}
        <${ErrorLine} error=${error} />
      </div>
    <//>`;
}
