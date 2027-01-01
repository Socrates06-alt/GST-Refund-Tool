// A list of the client's answers, such as the 17(5) list: what it has for each HSN or item
import { AddBox, Fields, useTyped } from "../../add.js";
import { api, Problem } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Cell, Icon, Remove, Status, say, sayProblem } from "../../parts.js";

/**
 * `columns` are its cells, and the first is what a row is called. `words` are { empty, added }.
 * `tip` is for the tour. A dropdown that's still blank is sent as nothing.
 */
export function SavedList({ path, list, tabs, columns, tip, words, width }) {
  const [adding, setAdding] = useState(false);
  const rows = list.value;
  const done = async (text) => { setAdding(false); say(text); await list.again(); };
  const bodyOf = (cells) => Object.fromEntries(columns.map(({ name, options }) => [name, cells[name] || (options ? null : "")]));
  return html`
    <div class="bar">${tabs}<button type="button" class="b" data-tip=${tip} onClick=${() => setAdding(true)}><${Icon} name="plus" />Add row</button></div>
    <main class="card long"><div class="scroll"><table class="t" style=${{ minWidth: width }}>
      <thead><tr><th scope="col">Status</th>${columns.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col">First found in</th><th scope="col"><span class="hidden">Remove</span></th></tr></thead>
      <tbody>
        ${rows.map((row) => html`<${Row} key=${row.id} row=${row} columns=${columns} bodyOf=${bodyOf} path=${path} onSaved=${() => list.again()} onRemoved=${() => done("Row removed")} />`)}
      </tbody>
    </table></div>
    ${!rows.length && html`<div class="empty"><strong>${words.empty}</strong></div>`}</main>
    ${adding && html`<${AddRow} columns=${columns} bodyOf=${bodyOf} path=${path} onAdded=${() => done(words.added)} onClose=${() => setAdding(false)} />`}`;
}

function AddRow({ path, columns, bodyOf, onAdded, onClose }) {
  const { typed, type, now } = useTyped({});
  const add = async () => {
    await api.post(path, bodyOf(now()));
    await onAdded();
  };
  return html`
    <${AddBox} title="Add row" names=${columns.map((one) => one.name)} onClose=${onClose} onAdd=${add}>
      ${(problem) => html`<${Fields} columns=${columns} values=${typed} problem=${problem} onType=${type} />`}<//>`;
}

/** Saved only when it's right. Until then what's typed stays, with its error. */
function Row({ row, path, columns, bodyOf, onSaved, onRemoved }) {
  const [typed, setTyped] = useState({});
  const [errors, setErrors] = useState([]);
  const cells = { ...row, ...typed };
  const save = async (name, text) => {
    const next = { ...typed, [name]: text };
    setTyped(next);
    try {
      await api.put(`${path}/${row.id}`, { ...bodyOf({ ...cells, ...next }), seen: row.version });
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
  const called = cells[columns[0].name];
  return html`
    <tr>
      <td class="status" style="min-width: 240px"><${Status} errors=${errors} text="Ready" /></td>
      ${columns.map(({ name, label, ...cell }) => html`<td data-field=${name}><${Cell} ...${cell} label=${`${label}, ${called}`} value=${cells[name]}
        bad=${errors.some((error) => error.field === name)} onSave=${(text) => save(name, text)} /></td>`)}
      <td class="soft">${row.first_found_in || "Added by hand"}</td>
      <td class="right"><${Remove} label=${`Remove ${called}`} onClick=${remove} /></td>
    </tr>`;
}
