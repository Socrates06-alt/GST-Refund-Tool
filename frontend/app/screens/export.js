// Screen 6: Export
import { api, Problem } from "../api.js";
import { html, useState } from "../lib.js";
import { ErrorLine, Icon, NoScreen, Top, say, sayProblem, useLoaded } from "../parts.js";
import { places } from "../places.js";
import { isZero, writeAmount } from "../write.js";
import { pathOf, useClaim } from "./claim.js";
import { goodToKnow } from "./good-to-know.js";

const HEADS = { value: "Taxable Value", igst: "Integrated Tax", cgst: "Central Tax", sgst: "State/UT Tax", cess: "Cess" };
// The two reversal lines of the utility, and its columns
const REVERSALS = { rvslCGST: "Rules 38, 42 and 43, and section 17(5)", rvslOthr: "Others" };
const REVERSAL_HEADS = { tolIGST: "Integrated Tax", tolCGST: "Central Tax", tolSGST: "State/UT Tax", tolCess: "Cess" };
const FIELDS = Object.keys(REVERSALS).flatMap((line) => Object.keys(REVERSAL_HEADS).map((head) => `${line}.${head}`));

export function Export({ client, claim }) {
  const loaded = useClaim(client, claim, async (path) => ({ files: await api.get(`${path}/export/files`) }));
  const summary = useLoaded(() => api.get(`/clients/${client}/claims/${claim}/export/summary`), []);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value || !(summary.value || summary.problem)) return html`<div class="page narrow" />`;
  return html`<${Summary} client=${client} path=${loaded.path} ...${loaded.value} summary=${summary.value} problem=${summary.problem} />`;
}

function Summary({ client, path, about, claim, files: before, summary, problem }) {
  const [files, setFiles] = useState(before);
  const [typed, setTyped] = useState({});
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

  const state = done ? "JSON created. The claim is now " + (claim.status === "Filed" ? "Filed" : "Exported") : step ? `${step}…` : problem ? "" : "No errors left";
  const wrong = refused?.errors.filter((error) => !FIELDS.includes(error.field)) ?? [];
  return html`
    <div class="page narrow">
      <${Top} title=${`Export ${claim.title}`} path=${[...pathOf(client, about), ...(done ? [] : [[claim.title, places.review(client, claim.id)]])]} here=${done ? `${claim.title} / Export` : "Export"} step="Export"
        links=${done ? {} : { Upload: places.upload(client, claim.id), Review: places.review(client, claim.id) }}
        lead=${!done && summary ? "Check the totals, fill the reversals, then create the JSON." : ""} />
      <main class="stack">
        ${problem && html`<section class="card empty"><strong>${problem.errors[0].name}</strong>${problem.errors[0].line}</section>`}
        ${summary && html`<${Totals} summary=${summary} /><${GoodToKnow} summary=${summary} />`}
        ${summary && !done && html`<${Reversals} typed=${typed} refused=${refused} onType=${setTyped} disabled=${Boolean(step)} />`}
      </main>
      ${wrong.map((error) => html`<${ErrorLine} error=${error} />`)}
      <div class="bar">
        <span aria-live="polite" style=${{ color: done ? "var(--green)" : "var(--body)" }}>${state}</span>
        <div class="group">${done
          ? html`<button type="button" class="b" onClick=${() => download(files)}><${Icon} name="download" />Download again</button><a class="b dark" href=${places.client(client)}>Done</a>`
          : html`<a class="b" href=${places.review(client, claim.id)}><${Icon} name="back" />Back to review</a>
            <button type="button" class="b dark" disabled=${!summary || Boolean(step)} onClick=${create}><${Icon} name="download" />Create JSON</button>`}</div>
      </div>
    </div>`;
}

function Totals({ summary }) {
  const { added, credit_notes: credit, in_1a: net, in_2b: whole, left_out_total: left, changed_total: changed } = summary;
  const heads = Object.keys(HEADS).filter((head) => head !== "cess" || !isZero(net.cess) || !isZero(credit.totals.cess));
  const line = (name, documents, totals, kind = "") => html`
    <tr class=${kind}><th scope="row">${name}</th><td class="n">${documents ?? ""}</td>${heads.map((head) => html`<td class="n">${writeAmount(totals[head])}</td>`)}</tr>`;
  const differs = (totals) => Object.values(totals).some((amount) => !isZero(amount));
  const same = !differs(left) && !differs(changed);
  return html`
    <section class="card" aria-label="Totals">
      <div class="scroll"><table class="t" style="min-width: 640px">
        <thead><tr><th scope="col">Totals</th><th scope="col" class="n">Documents</th>${heads.map((head) => html`<th scope="col" class="n">${HEADS[head]}</th>`)}</tr></thead>
        <tbody>
          ${line("Invoices and debit notes", added.documents, added.totals)}
          ${line("Credit notes", credit.documents, credit.totals)}
          ${line("Net", summary.invoices, net, "total")}
          ${!same && line("In 2B", null, whole)}
          ${differs(left) && line("Left out by you", null, left)}
          ${differs(changed) && line("Changed from 2B", null, changed)}
        </tbody>
      </table></div>
      <div class="settled"><${Icon} name="tick" />${same ? "Equals 2B" : "Equals 2B, with what was left out and changed"}. Total tax ${writeAmount(net.total_tax)}, eligible ITC ${writeAmount(summary.eligible_itc)}</div>
    </section>`;
}

function GoodToKnow({ summary }) {
  const [open, setOpen] = useState(null);
  const { found, nothing } = goodToKnow(summary);
  return html`
    <section class="card" aria-label="Good to know" style="padding: 24px 16px 16px">
      <h2 style="margin: 0 16px 8px">Good to know</h2>
      ${found.map(({ title, number, lines }) => html`
        <div class="fold" key=${title}>
          <button type="button" aria-expanded=${open === title} onClick=${() => setOpen(open === title ? null : title)}><span>${title}</span><span>${number}<${Icon} name="down" size="14" /></span></button>
          ${open === title && html`<ul>${lines.map((line) => html`<li>${line}</li>`)}</ul>`}
        </div>`)}
      ${nothing && html`<div class="soft small" style="padding: 8px 16px">${nothing}</div>`}
    </section>`;
}

function Reversals({ typed, refused, onType, disabled }) {
  const error = refused?.errors.find((one) => FIELDS.includes(one.field));
  return html`
    <section class="card padded">
      <div class="bar" style="margin-bottom: 16px">
        <div><h2>Reversals in GSTR-3B</h2><div class="soft small">Table 4(B). The JSON needs all eight amounts</div></div>
        <button type="button" class="b" disabled=${disabled} onClick=${() => onType(Object.fromEntries(FIELDS.map((field) => [field, "0"])))}>No reversals</button>
      </div>
      <div class="scroll"><div class="reversals">
        <span />${Object.values(REVERSAL_HEADS).map((head) => html`<span class="line right" style="padding-right: 17px">${head}</span>`)}
        ${Object.entries(REVERSALS).map(([group, name]) => html`<span>${name}</span>${Object.entries(REVERSAL_HEADS).map(([head, label]) => {
          const field = `${group}.${head}`;
          return html`<input class=${`f${refused?.of(field) ? " bad" : ""}`} inputmode="decimal" autocomplete="off" aria-label=${`${name}, ${label}`} disabled=${disabled}
            value=${typed[field] ?? ""} onInput=${(event) => onType({ ...typed, [field]: event.target.value })} />`;
        })}`)}
      </div></div>
      <${ErrorLine} error=${error} />
    </section>`;
}
