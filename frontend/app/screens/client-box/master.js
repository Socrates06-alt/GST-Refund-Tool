// The client's master: which category each supplier's HSN has
import { AddBox, Fields, useTyped } from "../../add.js";
import { api } from "../../api.js";
import { html, useMemo, useRef, useState } from "../../lib.js";
import { Cell, FileButton, Icon, LongTable, Remove, Status, say, sayProblem } from "../../parts.js";
import { count } from "../../write.js";

const COLUMNS = [
  { name: "gstin", label: "Supplier GSTIN", placeholder: "GSTIN", width: "190px" },
  { name: "name", label: "Supplier Name", placeholder: "Name", width: "240px" },
  { name: "hsn", label: "HSN", placeholder: "HSN", width: "130px", inputmode: "numeric" },
  { name: "category", label: "Category", width: "170px", options: ["Inputs", "Input Services", "Capital Goods"] },
];
const HEAD = html`<tr><th scope="col">Status</th>${COLUMNS.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col"><span class="hidden">Remove</span></th></tr>`;

/** Rows with an error come first, so they're found at once. */
const errorsFirst = (rows) => [...rows].sort((a, b) => Boolean(b.errors.length) - Boolean(a.errors.length)).map((row) => row.id);

export function Master({ path, list, tabs }) {
  const rows = list.value;
  // The order is kept while the client corrects, so no row jumps away
  const [order, setOrder] = useState(() => errorsFirst(rows));
  const [adding, setAdding] = useState(false);
  const [uploading, setUploading] = useState(false);
  const queue = useRef(Promise.resolve());
  const latest = useRef(rows);
  latest.current = rows;

  const all = useMemo(() => {
    const byId = new Map(rows.map((row) => [row.id, row]));
    const known = order.filter((id) => byId.has(id));
    const old = new Set(known);
    const added = rows.filter((row) => !old.has(row.id)).reverse();
    return [...added, ...known.map((id) => byId.get(id))];
  }, [rows, order]);

  /** One request at a time, each with the row as it is by then. */
  const send = (work) => {
    queue.current = queue.current.then(async () => {
      try {
        const next = await work();
        if (next) {
          latest.current = next;
          list.set(next);
        }
      } catch (problem) {
        sayProblem(problem);
        await list.again();
      }
    });
    return queue.current;
  };
  const now = (id) => latest.current.find((row) => row.id === id);
  const save = (row, name, typed) => send(() => {
    const { id, version, errors, ...cells } = now(row.id) ?? row;
    return api.put(`${path}/master/${id}`, { ...cells, [name]: typed, seen: version });
  });
  const remove = (row) => send(async () => {
    const next = await api.remove(`${path}/master/${row.id}`, now(row.id)?.version ?? row.version);
    say("Row removed");
    return next;
  });
  const added = (next) => { setAdding(false); list.set(next); say("Row added to the master"); };
  const upload = async ([file]) => {
    setUploading(true);
    try {
      const { rows: next, counted_as_blank: unread } = await api.sendFile(`${path}/master/file`, file);
      list.set(next);
      setOrder(errorsFirst(next));
      const wrong = next.filter((row) => row.errors.length).length;
      say(`Master uploaded. ${wrong ? `${count(wrong, "row has an error", "rows have errors")}, shown first` : "Every row is ready"}${unread.length ? `. ${count(unread.length, "cell")} couldn't be read and left blank` : ""}`);
    } catch (problem) {
      sayProblem(problem);
    }
    setUploading(false);
  };

  const draw = (n) => {
    const row = all[n];
    const { errors } = row;
    return html`
      <tr key=${row.id}>
        <td class="status" style="min-width: 280px"><${Status} errors=${errors} text="Ready" /></td>
        ${COLUMNS.map(({ name, label, ...cell }) => html`<td data-field=${name}><${Cell} key=${name} ...${cell} label=${`${label}, row ${n + 1}`} value=${row[name]}
          bad=${errors.some((error) => error.field === name)} onSave=${(typed) => save(row, name, typed)} /></td>`)}
        <td class="right"><${Remove} label=${`Remove row ${n + 1}`} onClick=${() => remove(row)} /></td>
      </tr>`;
  };
  return html`
    <div class="bar">${tabs}<div class="group">
      <${FileButton} tip="upload-master" onFiles=${upload} disabled=${uploading}>${uploading ? "Reading the file" : "Upload master"}<//>
      <button type="button" class="b" data-tip="add-master" onClick=${() => setAdding(true)}><${Icon} name="plus" />Add row</button>
    </div></div>
    <main class="card long">
      <${LongTable} head=${HEAD} columns=${COLUMNS.length + 2} rows=${all.length} row=${draw} style="min-width: 1060px" />
      ${!all.length && html`<div class="empty"><strong>No suppliers yet</strong></div>`}
    </main>
    ${adding && html`<${AddRow} path=${`${path}/master`} onAdded=${added} onClose=${() => setAdding(false)} />`}`;
}

function AddRow({ path, onAdded, onClose }) {
  const { typed, type, now } = useTyped({});
  return html`
    <${AddBox} title="Add row" names=${COLUMNS.map((one) => one.name)} onClose=${onClose} onAdd=${async () => onAdded(await api.post(path, now()))}>
      ${(problem) => html`<${Fields} columns=${COLUMNS} values=${typed} problem=${problem} onType=${type} />`}<//>`;
}
