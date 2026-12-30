// Screen 4: Review. The 1A inward sheet, with a Status column
import { api } from "../../api.js";
import { html, useCallback, useEffect, useRef, useState } from "../../lib.js";
import { Cell, Filter, Icon, LongTable, NoScreen, Pop, Search, Tabs, Top, say, sayProblem, useKept } from "../../parts.js";
import { go, places } from "../../places.js";
import { useHover } from "../../pop.js";
import { count, readMonth, today } from "../../write.js";
import { pathOf, useClaim } from "../claim.js";
import { AddRow } from "./add-row.js";
import { itemsOf } from "./choices.js";
import { LOOKS, fewer } from "./columns.js";
import { useSheet } from "./sheet.js";

const DOTS = { Errors: "red", Ready: "green" };
const KIND_DOTS = { Error: "red", Ready: "green", Note: "grey", "Left out": "grey" };
const EVERY = { All: "All statuses", Errors: "All errors", Ready: "All ready" };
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
  const [open, setOpen] = useState(null); // whose Status list is open: { id, pill, hovered }
  const [adding, setAdding] = useState(null); // the row whose invoice gets a new one, while that pop-up is open
  const [checking, setChecking] = useState(false);
  const [onlyWrong, setOnlyWrong, keepOnlyWrong] = useKept("error-columns");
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
  const hover = useHover((pill) => setOpen({ id: Number(pill.dataset.row), pill, hovered: true }), () => setOpen((now) => (now?.hovered ? null : now)));
  const inView = useCallback((first, last) => { sheet.show(first, last).catch(sayProblem); }, []);
  if (problem) return html`<${NoScreen} problem=${problem} />`;
  if (!sheet.counts) return html`<div class="page" />`;

  const short = onlyWrong && sheet.only === "Errors";
  const shown = short ? fewer(columns, sheet.toCorrect) : columns;
  const goTo = (id, column) => {
    setOpen(null);
    if (!shown.some((one) => one.column === column)) setOnlyWrong(false); // a note's cell can be a hidden one
    wanted.current = cellId(id, column);
    for (const [place, row] of sheet.rows) if (row.id === id) bringIntoView.current(place);
    sheet.redraw();
  };
  const pick = (only) => { setOpen(null); sheet.filter({ only, picked: [] }).catch(sayProblem); };
  const pickStatuses = (picked) => { setOpen(null); sheet.filter({ picked }).catch(sayProblem); };
  const find = (text) => {
    setSearch(text);
    clearTimeout(typing.current);
    typing.current = setTimeout(() => sheet.filter({ search: text.trim() }).catch(sayProblem), 250);
  };

  // --- Changes ---
  const tell = (answer, done, always = false) => {
    if (!answer) return;
    const { saved_in: savedIn, also_filled: also } = answer;
    const saved = savedIn.length && `Saved to the ${savedIn.join(" and the ")}`;
    const filled = also > 0 && `${saved ? "and filled" : "Filled"} on ${count(also, "more row")}`;
    const more = [saved, filled].filter(Boolean).join(", ");
    const text = always ? [done, more].filter(Boolean).join(". ") : more || done;
    if (text) say(text);
  };
  const type = async (id, column, typed) => {
    const versionOf = columns.find((one) => one.column === column).of_invoice ? "invoice_version" : "version";
    tell(await sheet.change(id, (row) => api.patch(`${sheet.path}/rows/${id}`, { seen: row[versionOf], column, typed })));
  };
  const startAdding = (id) => { setOpen(null); setAdding(sheet.row(id) ?? {}); };
  /** Refused until it's right, and then the pop-up shows why. */
  const add = async (row) => {
    const answer = await sheet.change(null, () => api.post(`${sheet.path}/rows`, row), { tell: true });
    const { cells, serial } = answer.rows.find((one) => one.id === answer.row);
    setAdding(null);
    setCurrent(answer.row);
    tell(answer, answer.joined ? `Added to row ${serial}, which has the same HSN, rate and category` : `Row added to ${cells.number}`, true);
    for (const [place, one] of sheet.rows) if (one.id === answer.row) bringIntoView.current(place);
  };
  const about1 = (id) => ({
    choose: (choice, done, option = "") => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/choice`, { seen: row.invoice_version, choice, option })).then((answer) => tell(answer, done)),
    leaveOut: (out, done) => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/left-out`, { seen: row.invoice_version, out })).then((answer) => tell(answer, done)),
    remove: () => sheet.change(id, (row) => api.remove(`${sheet.path}/rows/${id}`, row.version)).then((answer) => tell(answer, "Row removed")),
    addRow: () => startAdding(id),
    type: (column, typed) => type(id, column, typed),
    goTo: (column) => goTo(id, column),
    close: () => setOpen(null),
  });
  const undo = async () => {
    setOpen(null);
    tell(await sheet.change(null, () => api.post(`${sheet.path}/undo`, { change: sheet.lastChange })), "Undone");
  };

  const openList = (next) => {
    hover.clicked(next.pill);
    setOpen(open?.pill === next.pill && !open.hovered ? null : next); // a second click closes it
  };
  const recheck = async () => {
    setOpen(null);
    setChecking(true);
    try {
      const filled = await sheet.recheck();
      const wrong = sheet.counts.Errors;
      say([`Rechecked ${count(sheet.counts.All, "row")}`, filled && `${count(filled, "row")} filled from the master and 17(5) list`,
        wrong ? `${count(wrong, "row has an error", "rows have errors")}` : "No errors"].filter(Boolean).join(". "));
    } catch (problem) {
      sayProblem(problem);
    }
    setChecking(false);
  };

  const errors = sheet.counts.Errors;
  const opened = open && sheet.row(open.id);
  const draw = (n) => html`<${Row} key=${sheet.rows.get(n)?.id ?? `wait-${n}`} row=${sheet.rows.get(n)} columns=${shown} short=${short}
    on=${sheet.rows.get(n)?.id === current} onPick=${setCurrent} onType=${type} onOpen=${openList} hover=${hover} start=${readMonth(claim.last)} />`;
  return html`
    <div class="page full">
      <${Top} title=${`Review ${claim.title}`} path=${[...pathOf(client, about), [claim.title, places.files(client, claim.id)]]} here="Inward" step="Review" links=${{ Files: places.files(client, claim.id) }}>
        <button type="button" class="b" data-tip="recheck" disabled=${checking} onClick=${recheck}><${Icon} name="recheck" />${checking ? "Rechecking" : "Recheck"}</button>
        <button type="button" class="b" data-tip="undo" disabled=${sheet.lastChange === null} onClick=${undo}><${Icon} name="undo" />Undo</button>
        ${errors
          ? html`<button type="button" class="b" data-tip="export" disabled>Export<${Icon} name="next" /></button>`
          : html`<a class="b dark" data-tip="export" href=${places.export(client, claim.id)}>Export<${Icon} name="next" /></a>`}
      <//>
      <div class="bar">
        <div class="group">
          <${Tabs} label="Show rows" tip="show-rows" picked=${sheet.only} onPick=${pick} tabs=${["All", "Errors", "Ready"].map((name) => ({ name, count: sheet.counts[name], dot: DOTS[name] }))} />
          <${Filter} label="Filter by status" tip="filter" every=${EVERY[sheet.only]} picked=${sheet.picked} onPick=${pickStatuses}
            options=${sheet.statuses[sheet.only].map(({ name, kind, count: rows }) => ({ name, dot: KIND_DOTS[kind], count: rows }))} />
          ${sheet.only === "Errors" && html`<button type="button" data-tip="error-columns" class=${`b${onlyWrong ? " dark" : ""}`} aria-pressed=${onlyWrong} disabled=${!errors}
            onClick=${() => { setOpen(null); keepOnlyWrong(!onlyWrong); }}><${Icon} name="columns" />Error columns</button>`}
        </div>
        <div class="group" style="flex: 1 1 220px; justify-content: flex-end">
          <${Search} label="Search supplier, invoice or HSN" value=${search} onInput=${find} />
          <button type="button" class="b" data-tip="add-row" onClick=${() => startAdding(current)}><${Icon} name="plus" />Add row</button>
        </div>
      </div>
      <main class="card long" aria-label="1A inward rows">
        <${LongTable} kind=${short ? "sheet short" : "sheet"} rows=${sheet.found} row=${draw} head=${html`<${Head} columns=${shown} short=${short} />`} columns=${shown.length + (short ? 3 : 2)}
          onView=${inView} control=${bringIntoView} />
        ${!sheet.found && html`<div class="empty"><strong>${sheet.search ? "No match" : sheet.only === "Errors" ? "No errors" : "No rows"}</strong></div>`}
      </main>
      ${opened && html`<${Pop} key=${open.id} title=${[opened.cells.name || "New row", opened.cells.number].filter(Boolean).join(", ")} anchor=${open.pill} beside hover=${open.hovered ? hover : null}
        items=${itemsOf(opened, about1(opened.id))} onClose=${() => setOpen(null)} />`}
      ${adding && html`<${AddRow} path=${sheet.path} columns=${columns} to=${adding} onAdd=${add} onClose=${() => setAdding(null)} />`}
    </div>`;
}

/** With only a few columns, a blank one at the end takes up the rest of the width. */
const Head = ({ columns, short }) => html`
  <tr><th scope="col">Sr. No.</th><th scope="col">Status</th>
    ${columns.map(({ column, name }) => {
      const { heading = name, headingWidth, right } = LOOKS[column];
      return html`<th scope="col" class=${right ? "n" : ""}><div style=${{ width: headingWidth }}>${heading}</div></th>`;
    })}${short && html`<td class="rest" />`}</tr>`;

/** `start` is the month a calendar opens at, if its cell is blank. */
function Row({ row, columns, short, on, start, hover, onPick, onType, onOpen }) {
  if (!row) return html`<tr><td /><td><span class="line">Loading…</span></td><td colspan=${columns.length} /></tr>`;
  const { id, cells, errors, notes, status, more } = row;
  const explains = !row.left_out && errors.length + notes.length > 0; // otherwise it only offers choices
  const wrong = row.left_out ? [] : errors.map((error) => error.field);
  const colour = row.left_out ? "" : errors.length ? "red" : status === "Ready" ? "green" : "";
  const who = `for ${cells.name || `row ${row.serial}`} ${cells.number}`;
  const extra = !row.left_out && more > 0 ? ` +${more}` : "";
  return html`
    <tr class=${`${on ? "on" : ""} ${row.left_out ? "out" : ""}`} onClick=${() => onPick(id)} onFocusIn=${() => onPick(id)}>
      <td>${row.serial}</td>
      <td><button type="button" data-tip="status" class=${`pill ${colour}`} aria-haspopup="true" aria-label=${`Status ${who}, ${status}${extra}`}
        data-row=${id} onPointerMove=${explains ? hover.over : null} onPointerLeave=${explains ? hover.leave : null}
        onClick=${(event) => onOpen({ id, pill: event.currentTarget })}>
        <span class=${`dot ${colour}`} aria-hidden="true" />${status}${extra}<${Icon} name=${explains ? "info" : "down"} size="14" /></button></td>
      ${columns.map(({ column, name, options }) => {
        const { heading, headingWidth, right, ...look } = LOOKS[column];
        return html`<td key=${column} class=${right ? "n" : ""}><${Cell} ...${look} id=${cellId(id, column)} label=${`${name} ${who}`} value=${cells[column]}
          bad=${wrong.includes(column)} options=${options.length ? options : null} start=${start} last=${today()} onSave=${(typed) => onType(id, column, typed)} /></td>`;
      })}
      ${short && html`<td class="rest" />`}
    </tr>`;
}
