// The client's master: which category each supplier's HSN has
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
const BLANK = { gstin: "", name: "", hsn: "", category: "" };
const HEAD = html`<tr><th scope="col">Status</th>${COLUMNS.map(({ label }) => html`<th scope="col">${label}</th>`)}<th scope="col"><span class="hidden">Remove</span></th></tr>`;

/** Rows with an error come first, so they're found at once. */
const errorsFirst = (rows) => [...rows].sort((a, b) => Boolean(b.errors.length) - Boolean(a.errors.length)).map((row) => row.id);

export function Master({ path, list, tabs }) {
  const rows = list.value;
  // The order is kept while the client corrects, so no row jumps away
  const [order, setOrder] = useState(() => errorsFirst(rows));
  const [blank, setBlank] = useState(null); // a new row, not saved until something is typed
  const [uploading, setUploading] = useState(false);
  const queue = useRef(Promise.resolve());
  const latest = useRef(rows);
  latest.current = rows;
  const keys = useRef({}); // a new row keeps its place on the screen once it's saved, so typing goes on

  const shown = useMemo(() => {
    const byId = new Map(rows.map((row) => [row.id, row]));
    const known = order.filter((id) => byId.has(id));
    const old = new Set(known);
    const added = rows.filter((row) => !old.has(row.id)).reverse();
    return [...added, ...known.map((id) => byId.get(id))];
  }, [rows, order]);
  const all = blank ? [blank, ...shown] : shown;

  /** One request at a time, each with the row as it is by then. */
  const send = (work) => {
    queue.current = queue.current.then(async () => {
      try {
        const next = await work();
        if (next) { latest.current = next; list.set(next); }
      } catch (problem) {
        sayProblem(problem);
        await list.again();
      }
    });
    return queue.current;
  };
  const now = (id) => latest.current.find((row) => row.id === id);
  const save = (row, name, typed) => {
    if (row === blank && !typed.trim()) return Promise.resolve();
    return send(async () => {
      if (row.key && !row.id) {
        const before = new Set(latest.current.map((one) => one.id));
        const next = await api.post(`${path}/master`, { ...BLANK, [name]: typed });
        row.id = next.find((one) => !before.has(one.id))?.id;
        if (row.id) keys.current[row.id] = row.key;
        setBlank(null);
        return next;
      }
      const { id, version, errors, ...cells } = now(row.id) ?? row;
      return api.put(`${path}/master/${id}`, { ...cells, [name]: typed, seen: version });
    });
  };
  const remove = (row) => {
    if (row === blank) return setBlank(null);
    return send(async () => {
      const next = await api.remove(`${path}/master/${row.id}`, now(row.id)?.version ?? row.version);
      say("Row removed");
      return next;
    });
  };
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
    const errors = row.errors ?? [];
    return html`
      <tr key=${row.key ?? keys.current[row.id] ?? row.id}>
        <td class="status" style="min-width: 280px">${row === blank ? html`<span class="line">Type the supplier's details</span>` : html`<${Status} error=${errors[0]} more=${errors.length - 1} text="Ready" />`}</td>
        ${COLUMNS.map(({ name, label, ...cell }) => html`<td><${Cell} key=${name} ...${cell} label=${`${label}, row ${n + 1}`} value=${row[name]}
          bad=${errors.some((error) => error.field === name)} shown=${row === blank} onSave=${(typed) => save(row, name, typed)} /></td>`)}
        <td class="right"><${Remove} label=${`Remove row ${n + 1}`} onClick=${() => remove(row)} /></td>
      </tr>`;
  };
  return html`
    <div class="bar">${tabs}<div class="group">
      <${FileButton} onFiles=${upload} disabled=${uploading}>${uploading ? "Reading the file" : "Upload master"}<//>
      <button type="button" class="b" disabled=${Boolean(blank)} onClick=${() => setBlank({ ...BLANK, key: `new-${Date.now()}` })}><${Icon} name="plus" />Add row</button>
    </div></div>
    <main class="card long">
      <${LongTable} head=${HEAD} columns=${COLUMNS.length + 2} rows=${all.length} row=${draw} style="min-width: 1060px" />
      ${!all.length && html`<div class="empty"><strong>No suppliers yet</strong>Upload the master, or add rows. It also fills up as you review.</div>`}
    </main>
    <div class="soft">Rows with an error aren't used until they're corrected. The other rows are used.</div>`;
}
