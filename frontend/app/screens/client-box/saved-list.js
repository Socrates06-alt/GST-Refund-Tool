// A list of the client's answers: the 17(5) list, or the HSN of each item
import { AddBox, Fields, useTyped } from "../../add.js";
import { api, Problem } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Cell, Icon, LongTable, Remove, Status, say, sayProblem } from "../../parts.js";

/**
 * `columns` are its cells, and the first is what a row is called. `words` are { empty, added }.
 * `tip` is for the tour. `button` is beside Add row, and the rows are those of `list` unless given. A dropdown that's still blank is sent as nothing.
 */
export function SavedList({ path, list, tabs, columns, tip, words, width, button, rows = list.value }) {
  const [adding, setAdding] = useState(false);
  const done = async (text) => { setAdding(false); say(text); await list.again(); };
  const bodyOf = (cells) => Object.fromEntries(columns.map(({ name, options }) => [name, cells[name] || (options ? null : "")]));
  const head = html`<tr><th scope="col">Status</th>${columns.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col">First found in</th><th scope="col"><span class="hidden">Remove</span></th></tr>`;
  const draw = (n) => html`<${Row} key=${rows[n].id} row=${rows[n]} columns=${columns} bodyOf=${bodyOf} path=${path} onSaved=${() => list.again()} onRemoved=${() => done("Row removed")} />`;
  return html`
    <div class="bar">${tabs}<div class="group">${button}<button type="button" class="b" data-tip=${tip} onClick=${() => setAdding(true)}><${Icon} name="plus" />Add row</button></div></div>
    <main class="card long">
      <${LongTable} head=${head} columns=${columns.length + 3} rows=${rows.length} row=${draw} style=${{ minWidth: width }} />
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

/** What's typed is saved only when it's right. Until then it stays, with its error. */
function Row({ row, path, columns, bodyOf, onSaved, onRemoved }) {
  const [typed, setTyped] = useState({});
  const [refused, setRefused] = useState([]);
  const errors = refused.length ? refused : row.errors ?? [];
  const cells = { ...row, ...typed };
  const save = async (name, text) => {
    const next = { ...typed, [name]: text };
    setTyped(next);
    try {
      await api.put(`${path}/${row.id}`, { ...bodyOf({ ...cells, ...next }), seen: row.version });
      setRefused([]);
      await onSaved();
      setTyped({});
    } catch (problem) {
      if (problem instanceof Problem && problem.status === 422) setRefused(problem.errors);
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
      <td class="soft">${row.first_found_in || "Added by you"}</td>
      <td class="right"><${Remove} label=${`Remove ${called}`} onClick=${remove} /></td>
    </tr>`;
}
