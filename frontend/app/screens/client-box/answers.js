// The client's 17(5) list: whether ITC is blocked for an HSN
import { AddBox, Fields, useTyped } from "../../add.js";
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
    <div class="bar">${tabs}<button type="button" class="b" data-tip="add-answer" onClick=${() => setAdding(true)}><${Icon} name="plus" />Add row</button></div>
    <main class="card long"><div class="scroll"><table class="t" style="min-width: 1000px">
      <thead><tr><th scope="col">Status</th>${COLUMNS.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col">First found in</th><th scope="col"><span class="hidden">Remove</span></th></tr></thead>
      <tbody>
        ${rows.map((row) => html`<${Answer} key=${row.id} row=${row} path=${`${path}/blocked-credit`} onSaved=${() => list.again()} onRemoved=${() => done("Row removed")} />`)}
      </tbody>
    </table></div>
    ${!rows.length && html`<div class="empty"><strong>No answers yet</strong></div>`}</main>
    ${adding && html`<${AddRow} path=${`${path}/blocked-credit`} onAdded=${() => done("Answer added")} onClose=${() => setAdding(false)} />`}`;
}

function AddRow({ path, onAdded, onClose }) {
  const { typed, type, now } = useTyped({});
  const add = async () => {
    await api.post(path, { ...now(), answer: now().answer || null });
    await onAdded();
  };
  return html`
    <${AddBox} title="Add row" names=${COLUMNS.map((one) => one.name)} onClose=${onClose} onAdd=${add}>
      ${(problem) => html`<${Fields} columns=${COLUMNS} values=${typed} problem=${problem} onType=${type} />`}<//>`;
}

/** Saved only when it's right. Until then what's typed stays, with its error. */
function Answer({ row, path, onSaved, onRemoved }) {
  const [typed, setTyped] = useState({});
  const [errors, setErrors] = useState([]);
  const cells = { ...row, ...typed };
  const save = async (name, text) => {
    const next = { ...typed, [name]: text };
    setTyped(next);
    const { hsn, item, answer } = { ...cells, ...next };
    const body = { hsn, item, answer: answer || null };
    try {
      await api.put(`${path}/${row.id}`, { ...body, seen: row.version });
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
      await api.remove(`${path}/${row.id}`, row.version);
      onRemoved();
    } catch (problem) {
      sayProblem(problem);
    }
  };
  const name = cells.hsn;
  return html`
    <tr>
      <td class="status" style="min-width: 240px"><${Status} errors=${errors} text="Ready" /></td>
      ${COLUMNS.map(({ name: field, label, ...cell }) => html`<td data-field=${field}><${Cell} ...${cell} label=${`${label}, ${name}`} value=${cells[field]}
        bad=${errors.some((error) => error.field === field)} onSave=${(text) => save(field, text)} /></td>`)}
      <td class="soft">${row.first_found_in || "Added by hand"}</td>
      <td class="right"><${Remove} label=${`Remove ${name}`} onClick=${remove} /></td>
    </tr>`;
}
