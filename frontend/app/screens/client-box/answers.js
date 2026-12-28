// The client's 17(5) list: whether ITC is blocked for an HSN
import { api, Problem } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Cell, Icon, Remove, Status, say, sayProblem } from "../../parts.js";

const COLUMNS = [
  { name: "hsn", label: "HSN/SAC", placeholder: "HSN", width: "130px", inputmode: "numeric" },
  { name: "item", label: "Item", placeholder: "Item", width: "360px" },
  { name: "answer", label: "17(5) answer", width: "160px", options: ["No", "Yes", "Partially"] },
];

export function Answers({ path, list, tabs }) {
  const [adding, setAdding] = useState(false);
  const rows = list.value;
  const done = async (text) => { setAdding(false); say(text); await list.again(); };
  return html`
    <div class="bar">${tabs}<button type="button" class="b" disabled=${adding} onClick=${() => setAdding(true)}><${Icon} name="plus" />Add row</button></div>
    <main class="card long"><div class="scroll"><table class="t" style="min-width: 1000px">
      <thead><tr><th scope="col">Status</th>${COLUMNS.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col">First found in</th><th scope="col"><span class="hidden">Remove</span></th></tr></thead>
      <tbody>
        ${adding && html`<${Answer} key="new" path=${`${path}/blocked-credit`} onSaved=${() => done("Answer added")} onRemoved=${() => setAdding(false)} />`}
        ${rows.map((row) => html`<${Answer} key=${row.id} row=${row} path=${`${path}/blocked-credit`} onSaved=${() => list.again()} onRemoved=${() => done("Row removed")} />`)}
      </tbody>
    </table></div>
    ${!rows.length && !adding && html`<div class="empty"><strong>Nothing here yet</strong>Answers given in the review come here.</div>`}</main>
    <div class="soft">New answers from the review are added here. Exported and filed claims never change.</div>`;
}

/** Saved only when it's right. Until then what's typed stays, with its error. */
function Answer({ row, path, onSaved, onRemoved }) {
  const [typed, setTyped] = useState({});
  const [errors, setErrors] = useState([]);
  const cells = { hsn: "", item: "", answer: "", ...row, ...typed };
  const save = async (name, text) => {
    const next = { ...typed, [name]: text };
    setTyped(next);
    const { hsn, item, answer } = { ...cells, ...next };
    const body = { hsn, item, answer: answer || null };
    try {
      if (row) await api.put(`${path}/${row.id}`, { ...body, seen: row.version });
      else await api.post(path, body);
      setErrors([]);
      await onSaved();
      setTyped({});
    } catch (problem) {
      if (problem instanceof Problem && problem.status === 422) setErrors(problem.errors);
      else { sayProblem(problem); setTyped({}); }
    }
  };
  const remove = async () => {
    try {
      if (row) await api.remove(`${path}/${row.id}`, row.version);
      onRemoved();
    } catch (problem) {
      sayProblem(problem);
    }
  };
  const name = cells.hsn || "new row";
  return html`
    <tr>
      <td class="status" style="min-width: 240px">${row || errors.length ? html`<${Status} error=${errors[0]} more=${errors.length - 1} text="Ready" />` : html`<span class="line">Type the HSN and pick an answer</span>`}</td>
      ${COLUMNS.map(({ name: field, label, ...cell }) => html`<td><${Cell} ...${cell} label=${`${label}, ${name}`} value=${cells[field]}
        bad=${errors.some((error) => error.field === field)} shown=${!row} onSave=${(text) => save(field, text)} /></td>`)}
      <td class="soft">${row ? row.first_found_in || "Added by hand" : ""}</td>
      <td class="right"><${Remove} label=${`Remove ${name}`} onClick=${remove} /></td>
    </tr>`;
}
