// Screen 5: Review. The 1A inward sheet, with a Status column
import { api } from "../../api.js";
import { html, useCallback, useEffect, useRef, useState } from "../../lib.js";
import { Cell, Down, LongTable, NoScreen, Pop, Search, Tabs, Top, say, sayProblem } from "../../parts.js";
import { go, places } from "../../places.js";
import { count } from "../../write.js";
import { pathOf, useClaim } from "../claim.js";
import { itemsOf } from "./choices.js";
import { LOOKS } from "./columns.js";
import { useSheet } from "./sheet.js";

const DOTS = { Errors: "red", Ready: "green" };
const cellId = (row, column) => `${column}-${row}`;

export function Review({ client, claim }) {
  const loaded = useClaim(client, claim, async (path, { status, needs_filling: old }) => {
    if (status !== "Draft" || old) return {};
    await api.post(`${path}/inward/open`);
    return { columns: await api.get(`${path}/inward/columns`) };
  });
  const { value } = loaded;
  const elsewhere = value && !value.columns; // exported, or its files have changed
  useEffect(() => { if (elsewhere) go(places.claim(client, value.claim)); }, [elsewhere]);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!value || elsewhere) return html`<div class="page" />`;
  return html`<${SheetScreen} client=${client} path=${loaded.path} ...${value} />`;
}

function SheetScreen({ client, path, about, claim, columns }) {
  const sheet = useSheet(path);
  const [current, setCurrent] = useState(null); // the row clicked last, for Add row
  const [open, setOpen] = useState(null); // whose Status list is open: { id, pill, under }
  const [search, setSearch] = useState("");
  const [problem, setProblem] = useState(null);
  const wanted = useRef(null); // the cell to go to, once it's drawn
  const bringIntoView = useRef();
  const typing = useRef();

  useEffect(() => { sheet.reload().catch(setProblem); return () => clearTimeout(typing.current); }, []);
  useEffect(() => {
    const cell = wanted.current && document.getElementById(wanted.current);
    if (!cell) return;
    wanted.current = null;
    cell.focus();
  });
  const inView = useCallback((first, last) => { sheet.show(first, last).catch(sayProblem); }, []);
  if (problem) return html`<${NoScreen} problem=${problem} />`;
  if (!sheet.counts) return html`<div class="page" />`;

  const goTo = (id, column) => {
    setOpen(null);
    wanted.current = cellId(id, column);
    for (const [place, row] of sheet.rows) if (row.id === id) bringIntoView.current(place);
    sheet.redraw();
  };
  const pick = (only) => { setOpen(null); sheet.filter({ only }).catch(sayProblem); };
  const find = (text) => {
    setSearch(text);
    clearTimeout(typing.current);
    typing.current = setTimeout(() => sheet.filter({ search: text.trim() }).catch(sayProblem), 250);
  };

  // --- Changes ---
  const tell = (answer, done) => {
    if (!answer) return;
    const { saved_in: savedIn, also_filled: also } = answer;
    const saved = savedIn.length && `Saved to the ${savedIn.join(" and the ")}`;
    const filled = also > 0 && `${saved ? "and filled" : "Filled"} on ${count(also, "more row")}`;
    const text = [saved, filled].filter(Boolean).join(", ") || done;
    if (text) say(text);
  };
  const type = async (id, column, typed) => {
    const versionOf = columns.find((one) => one.column === column).of_invoice ? "invoice_version" : "version";
    tell(await sheet.change(id, (row) => api.patch(`${sheet.path}/rows/${id}`, { seen: row[versionOf], column, typed })));
  };
  const addRow = async (below) => {
    setOpen(null);
    const source = below && sheet.row(below);
    if (sheet.only === "Ready" || (!source && (sheet.only !== "All" || sheet.search))) {
      if (!source) setSearch("");
      await sheet.filter(source ? { only: "All" } : { only: "All", search: "" });
    }
    const answer = await sheet.change(null, () => api.post(`${sheet.path}/rows`, { below: source ? source.id : null }));
    if (!answer) return;
    const added = answer.rows.reduce((last, row) => (row.added && row.id > (last?.id ?? 0) ? row : last), null);
    say(source ? `Row added to ${source.cells.number}` : "Row added at the end");
    setCurrent(added.id);
    if (sheet.only === "All" && !sheet.search) bringIntoView.current(added.serial - 1);
    goTo(added.id, source ? "hsn" : "gstin");
  };
  const about1 = (id) => ({
    choose: (choice, done) => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/choice`, { seen: row.invoice_version, choice })).then((answer) => tell(answer, done)),
    leaveOut: (out, done) => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/left-out`, { seen: row.invoice_version, out })).then((answer) => tell(answer, done)),
    remove: () => sheet.change(id, (row) => api.remove(`${sheet.path}/rows/${id}`, row.version)).then((answer) => tell(answer, "Row removed")),
    addRow: () => addRow(id),
    type: (column, typed) => type(id, column, typed),
    goTo: (column) => goTo(id, column),
    close: () => setOpen(null),
  });
  const closeIfMoved = () => { // only if the status it's under has moved away from it
    const { top, left } = open ? open.pill.getBoundingClientRect() : {};
    if (open && (top !== open.under.top || left !== open.under.left)) setOpen(null);
  };
  const undo = async () => {
    setOpen(null);
    tell(await sheet.change(null, () => api.post(`${sheet.path}/undo`, { change: sheet.lastChange })), "Undone");
  };

  const errors = sheet.counts.Errors;
  const opened = open && sheet.row(open.id);
  const draw = (n) => html`<${Row} key=${sheet.rows.get(n)?.id ?? `wait-${n}`} row=${sheet.rows.get(n)} columns=${columns}
    on=${sheet.rows.get(n)?.id === current} onPick=${setCurrent} onType=${type} onOpen=${setOpen} />`;
  return html`
    <div class="page full">
      <${Top} title=${`Review ${claim.title}`} path=${[...pathOf(client, about), [claim.title, places.upload(client, claim.id)]]} here="Inward">
        <span class="soft">${errors ? `${count(errors, "row has", "rows have")} errors` : "Ready to export"}</span>
        <button type="button" class="b" disabled=${sheet.lastChange === null} onClick=${undo}>Undo</button>
        ${errors
          ? html`<button type="button" class="b" disabled>Export</button>`
          : html`<a class="b dark" href=${places.export(client, claim.id)}>Export</a>`}
      <//>
      <div class="bar">
        <${Tabs} label="Show rows" picked=${sheet.only} onPick=${pick} tabs=${["All", "Errors", "Ready"].map((name) => ({ name, count: sheet.counts[name], dot: DOTS[name] }))} />
        <div class="group" style="flex: 1 1 220px; justify-content: flex-end">
          <${Search} label="Search supplier, invoice or HSN" value=${search} onInput=${find} />
          <button type="button" class="b" onClick=${() => addRow(current)}>Add row</button>
        </div>
      </div>
      <main class="card long" aria-label="1A inward rows">
        <${LongTable} kind="sheet" rows=${sheet.found} row=${draw} head=${html`<${Head} columns=${columns} />`} columns=${columns.length + 2}
          onView=${inView} control=${bringIntoView} onScroll=${closeIfMoved} />
        ${!sheet.found && html`<div class="empty"><strong>Nothing here</strong>${sheet.search ? "No row matches your search." : sheet.only === "Errors" ? "No errors left. You can export." : "No rows with this status."}</div>`}
      </main>
      ${opened && html`<${Pop} title=${[opened.cells.name || "New row", opened.cells.number].filter(Boolean).join(", ")} under=${open.under}
        items=${itemsOf(opened, about1(opened.id))} onClose=${() => setOpen(null)} />`}
    </div>`;
}

const Head = ({ columns }) => html`
  <tr><th scope="col">Sr. No.</th><th scope="col">Status</th>
    ${columns.map(({ column, name }) => {
      const { heading = name, headingWidth, right } = LOOKS[column];
      return html`<th scope="col" class=${right ? "n" : ""}><div style=${{ width: headingWidth }}>${heading}</div></th>`;
    })}</tr>`;

function Row({ row, columns, on, onPick, onType, onOpen }) {
  if (!row) return html`<tr><td /><td><span class="line">Loading…</span></td><td colspan=${columns.length} /></tr>`;
  const { id, cells, errors, status, more } = row;
  const wrong = row.left_out ? [] : errors.map((error) => error.field);
  const colour = row.left_out ? "" : errors.length ? "red" : status === "Ready" ? "green" : "";
  const who = `for ${cells.name || `row ${row.serial}`} ${cells.number}`;
  const extra = !row.left_out && more > 0 ? ` +${more}` : "";
  return html`
    <tr class=${`${on ? "on" : ""} ${row.left_out ? "out" : ""}`} onClick=${() => onPick(id)} onFocusIn=${() => onPick(id)}>
      <td>${row.serial}</td>
      <td><button type="button" class=${`pill ${colour}`} aria-haspopup="true" aria-label=${`Status ${who}, ${status}${extra}`}
        onClick=${(event) => onOpen({ id, pill: event.currentTarget, under: event.currentTarget.getBoundingClientRect() })}>
        <span class=${`dot ${colour}`} aria-hidden="true" />${status}${extra}<${Down} /></button></td>
      ${columns.map(({ column, name, options }) => {
        const { heading, headingWidth, right, ...look } = LOOKS[column];
        return html`<td key=${column} class=${right ? "n" : ""}><${Cell} ...${look} id=${cellId(id, column)} label=${`${name} ${who}`} value=${cells[column]}
          bad=${wrong.includes(column)} options=${options.length ? options : null} onSave=${(typed) => onType(id, column, typed)} /></td>`;
      })}
    </tr>`;
}
