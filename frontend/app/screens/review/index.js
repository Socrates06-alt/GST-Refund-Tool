// Screen 4: Review. The two sheets of 1A, inward and outward, each with a Status column
import { api } from "../../api.js";
import { html, useCallback, useEffect, useRef, useState } from "../../lib.js";
import { Cell, Filter, Icon, LongTable, NoScreen, Pop, Search, Tabs, Top, say, sayProblem, useKept, useLoaded } from "../../parts.js";
import { go, places } from "../../places.js";
import { useHover } from "../../pop.js";
import { Wait } from "../../stage.js";
import { count, readMonth, today } from "../../write.js";
import { Opened, pathOf } from "../claim.js";
import { AddRow } from "./add-row.js";
import { itemsOf, optionsFor } from "./choices.js";
import { SIDES, fewer } from "./columns.js";
import { Correction } from "./correction.js";
import { LeaveOutAll } from "./leave-out-all.js";
import { useSheet } from "./sheet.js";
import { Split } from "./split.js";
import { Suggestions } from "./suggestions.js";

const DOTS = { Errors: "red", Ready: "green" };
const KIND_DOTS = { Error: "red", Ready: "green", Note: "grey", "Left out": "grey" };
const EVERY = { All: "All statuses", Errors: "All errors", Ready: "All ready" };
const cellId = (row, column) => `${column}-${row}`;

/** `side` is the sheet that's open. `only` is what Export sent the client to: "errors", or nothing. */
export const Review = ({ client, claim, side = "inward", only }) => html`
  <${Opened} client=${client} claim=${claim} step="Review">${(about) => html`<${Sides} client=${client} open=${side} only=${only} ...${about} />`}<//>`;

/** Both sheets are kept, so each is as it was left, and the errors of both are known. */
function Sides({ path, open, only, ...more }) {
  const first = (side) => (only === "errors" && side === open ? "Errors" : "All");
  const sheets = { inward: useSheet(`${path}/inward`, first("inward")), outward: useSheet(`${path}/outward`, first("outward")) };
  const columns = useLoaded(async () => {
    const load = async ([name, sheet]) => [name, (await Promise.all([api.get(`${path}/${name}/columns`), sheet.open()]))[0]];
    return Object.fromEntries(await Promise.all(Object.entries(sheets).map(load)));
  }, []);
  if (columns.problem) return html`<${NoScreen} problem=${columns.problem} />`;
  if (!columns.value) return html`<${Wait} />`;
  return html`<${SheetScreen} key=${open} side=${SIDES[open]} sheets=${sheets} sheet=${sheets[open]} columns=${columns.value[open]} ...${more} />`;
}

function SheetScreen({ client, side, sheets, sheet, about, claim, columns }) {
  const [current, setCurrent] = useState(null); // the row clicked last, for Add row
  const [open, setOpen] = useState(null); // whose Status list is open: { id, pill, hovered }
  const [adding, setAdding] = useState(null); // the row whose invoice gets a new one, while that pop-up is open
  const [splitting, setSplitting] = useState(null); // the row to split, while that pop-up is open
  const [offers, setOffers] = useState(null); // the suggestions, while their pop-up is open
  const [correction, setCorrection] = useState(null); // what to change too, while its pop-up is open
  const [checking, setChecking] = useState(false);
  const [onlyWrong, setOnlyWrong, keepOnlyWrong] = useKept("error-columns");
  const [search, setSearch] = useState(sheet.search);
  const wanted = useRef(null); // the cell to go to, once it's drawn
  const bringIntoView = useRef();
  const typing = useRef();

  useEffect(() => () => clearTimeout(typing.current), []);
  useEffect(() => {
    const cell = wanted.current && document.getElementById(wanted.current);
    if (!cell) return;
    wanted.current = null;
    cell.focus();
  });
  const hover = useHover((pill) => setOpen({ id: Number(pill.dataset.row), pill, hovered: true }), () => setOpen((now) => (now?.hovered ? null : now)));
  const inView = useCallback((first, last) => { sheet.show(first, last).catch(sayProblem); }, []);

  const short = onlyWrong && sheet.only === "Errors";
  const shown = short ? fewer(columns, sheet.toCorrect, side.bill) : columns;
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
    setCorrection(answer.correction);
    const { saved_in: savedIn, also_filled: also } = answer;
    const saved = savedIn.length && `Saved to ${savedIn.map((list) => `the ${list === "Items" ? "master" : list}`).join(" and ")}`;
    const filled = also > 0 && `${saved ? "and filled" : "Filled"} on ${count(also, "more row")}`;
    const more = [saved, filled].filter(Boolean).join(", ");
    const text = always ? [done, more].filter(Boolean).join(". ") : more || done;
    if (text) say(text);
  };
  const type = async (id, column, typed) => {
    const versionOf = columns.find((one) => one.column === column).of_invoice ? "invoice_version" : "version";
    tell(await sheet.change(id, (row) => api.patch(`${sheet.path}/rows/${id}`, { seen: row[versionOf], column, typed })));
  };
  const correct = async ({ row_id: id, part }) => {
    const { version } = sheet.row(id) ?? {};
    await sheet.after(() => {}); // a cell the client was typing in is saved by this click
    if (sheet.row(id)?.version !== version) return; // and then there's a new suggestion, or none
    tell(await sheet.change(id, (row) => api.post(`${sheet.path}/rows/${id}/correction`, { seen: row.version, part })));
  };
  const startAdding = (id) => { setOpen(null); setAdding(sheet.row(id) ?? {}); };
  /** Refused until it's right, and then the pop-up shows why. */
  const add = async (row) => {
    const answer = await sheet.change(null, () => api.post(`${sheet.path}/rows`, row), { tell: true });
    const { cells, serial } = answer.rows.find((one) => one.id === answer.row);
    setAdding(null);
    setCurrent(answer.row);
    tell(answer, answer.joined ? `Added to row ${serial}, which has the same ${side.joins}` : `Row added to ${cells.number}`, true);
    for (const [place, one] of sheet.rows) if (one.id === answer.row) bringIntoView.current(place);
  };
  const split = async (wanted) => {
    const { id, invoice_id: invoice, cells } = splitting;
    const answer = await sheet.change(id, () => api.post(`${sheet.path}/invoices/${invoice}/split`, wanted), { tell: true });
    setSplitting(null);
    tell(answer, `${cells.number} split into 2 rows`, true);
  };
  const about1 = (id) => ({
    choose: (choice, done, option = "") => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/choice`, { seen: row.invoice_version, choice, option, row_id: id })).then((answer) => tell(answer, done)),
    leaveOut: (out, done) => sheet.change(id, (row) => api.post(`${sheet.path}/invoices/${row.invoice_id}/left-out`, { seen: row.invoice_version, out })).then((answer) => tell(answer, done)),
    leaveOutRow: (out, done) => sheet.change(id, (row) => api.post(`${sheet.path}/rows/${id}/left-out`, { seen: row.version, out })).then((answer) => tell(answer, done)),
    remove: () => sheet.change(id, (row) => api.remove(`${sheet.path}/rows/${id}`, row.version)).then((answer) => tell(answer, "Row removed")),
    addRow: () => startAdding(id),
    split: () => setSplitting(sheet.row(id)),
    type: (column, typed) => type(id, column, typed),
    goTo: (column) => goTo(id, column),
    close: () => setOpen(null),
  });
  const leaveOutAll = async () => {
    const { toLeaveOut: number, picked: statuses, search: text } = sheet;
    tell(await sheet.change(null, () => api.post(`${sheet.path}/left-out`, { statuses, search: text, count: number })), `${number} invoices left out`);
  };
  const undo = async () => {
    setOpen(null);
    tell(await sheet.change(null, () => api.post(`${sheet.path}/undo`, { change: sheet.lastChange })), "Undone");
  };

  const showSuggestions = async () => {
    setOpen(null);
    try {
      setOffers(await sheet.after(() => api.get(`${sheet.path}/suggestions`)));
    } catch (problem) {
      sayProblem(problem);
    }
  };
  const useSuggestions = async (picked, rows) => {
    const answer = await sheet.change(null, () => api.post(`${sheet.path}/suggestions`, { picked }));
    setOffers(null);
    if (answer) say(`${side.suggests} filled on ${count(rows, "row")}${answer.saved_in.length ? ". Saved to the master" : ""}`);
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
      say([`Rechecked ${count(sheet.counts.All, "row")}`, filled && `${count(filled, "row")} filled from ${side.fills}`,
        wrong ? `${count(wrong, "row has an error", "rows have errors")}` : "No errors"].filter(Boolean).join(". "));
    } catch (problem) {
      sayProblem(problem);
    }
    setChecking(false);
  };

  const errors = sheet.counts.Errors;
  const anyErrors = Object.values(sheets).some(({ counts }) => counts.Errors > 0);
  const opened = open && sheet.row(open.id);
  const draw = (n) => html`<${Row} key=${sheet.rows.get(n)?.id ?? `wait-${n}`} row=${sheet.rows.get(n)} looks=${side.looks} columns=${shown} short=${short}
    on=${sheet.rows.get(n)?.id === current} onPick=${setCurrent} onType=${type} actions=${about1} onOpen=${openList} hover=${hover} start=${readMonth(claim.last)} />`;
  return html`
    <div class="page full">
      <${Top} title=${`Review ${claim.title}`} path=${[...pathOf(client, about), [claim.title, places.files(client, claim.id)]]} here=${side.name} step="Review" links=${places.steps(client, claim.id)}
        beside=${html`<${Tabs} label="Side" tip="side" picked=${side.name} onPick=${(name) => go(places.review(client, claim.id, name.toLowerCase()))}
          tabs=${Object.entries(SIDES).map(([key, { name }]) => ({ name, count: sheets[key].counts.Errors, dot: sheets[key].counts.Errors ? "red" : "green" }))} />`}>
        <button type="button" class="b" data-tip="recheck" disabled=${checking} onClick=${recheck}><${Icon} name="recheck" />${checking ? "Rechecking" : "Recheck"}</button>
        <button type="button" class="b" data-tip="undo" disabled=${sheet.lastChange === null} onClick=${undo}><${Icon} name="undo" />Undo</button>
        <a class=${`b${anyErrors ? "" : " dark"}`} data-tip="export" href=${places.export(client, claim.id)}>Export<${Icon} name="next" /></a>
      <//>
      <div class="bar">
        <div class="group">
          <${Tabs} label="Show rows" tip="show-rows" picked=${sheet.only} onPick=${pick} tabs=${["All", "Errors", "Ready"].map((name) => ({ name, count: sheet.counts[name], dot: DOTS[name] }))} />
          <${Filter} label="Filter by status" tip="filter" every=${EVERY[sheet.only]} picked=${sheet.picked} onPick=${pickStatuses}
            options=${sheet.statuses[sheet.only].map(({ name, kind, count: rows }) => ({ name, dot: KIND_DOTS[kind], count: rows }))} />
          ${sheet.toLeaveOut > 1 && html`<${LeaveOutAll} count=${sheet.toLeaveOut} onLeaveOut=${leaveOutAll} />`}
          ${sheet.only === "Errors" && html`<button type="button" data-tip="error-columns" class=${`b${onlyWrong ? " dark" : ""}`} aria-pressed=${onlyWrong} disabled=${!errors}
            onClick=${() => { setOpen(null); keepOnlyWrong(!onlyWrong); }}><${Icon} name="columns" />Flagged</button>`}
        </div>
        <div class="group" style="flex: 1 1 220px; justify-content: flex-end">
          ${sheet.suggestions > 0 && html`<button type="button" class="b" data-tip="use-suggestions" onClick=${showSuggestions}><${Icon} name="tick" />Suggestions <span class="count">${sheet.suggestions}</span></button>`}
          <${Search} label=${side.search} value=${search} onInput=${find} />
          <button type="button" class="b" data-tip="add-row" onClick=${() => startAdding(current)}><${Icon} name="plus" />Add row</button>
        </div>
      </div>
      <main class="card long" aria-label=${`1A ${side.name.toLowerCase()} rows`}>
        <${LongTable} kind=${`sheet ${side.name.toLowerCase()}${short ? " short" : ""}`} rows=${sheet.found} row=${draw} head=${html`<${Head} looks=${side.looks} columns=${shown} short=${short} />`} columns=${shown.length + (short ? 3 : 2)}
          onView=${inView} control=${bringIntoView} />
        ${!sheet.found && html`<div class="empty"><strong>${sheet.search ? "No match" : sheet.only === "Errors" ? "No errors" : "No rows"}</strong></div>`}
      </main>
      ${opened && html`<${Pop} key=${open.id} title=${titleOf(opened)} anchor=${open.pill} beside hover=${open.hovered ? hover : null}
        items=${itemsOf(opened, about1(opened.id))} onClose=${() => setOpen(null)} />`}
      ${correction && html`<${Correction} key=${`${correction.row_id}-${correction.part}`} correction=${correction} cell=${(column) => document.getElementById(cellId(correction.row_id, column))}
        onUse=${() => correct(correction)} onClose=${() => setCorrection(null)} />`}
      ${adding && html`<${AddRow} path=${sheet.path} side=${side} columns=${columns} to=${adding} onAdd=${add} onClose=${() => setAdding(null)} />`}
      ${splitting && html`<${Split} path=${sheet.path} to=${splitting} categories=${columns.find((one) => one.column === "category").options} onSplit=${split} onClose=${() => setSplitting(null)} />`}
      ${offers && html`<${Suggestions} side=${side.name} offers=${offers} onUse=${useSuggestions} onClose=${() => setOffers(null)} />`}
    </div>`;
}

/** Whose bill it is. Outward has no names, so it's what kind of document it is. */
const titleOf = ({ alone, cells: { name, supply_type: supply, document_type: kind, number } }) => (alone ? supply : [name ?? kind] .concat(number).filter(Boolean).join(", ") || "New row");

/** With only a few columns, a blank one at the end takes up the rest of the width. */
const Head = ({ looks, columns, short }) => html`
  <tr><th scope="col">Sr. No.</th><th scope="col">Status</th>
    ${columns.map(({ column, name }) => {
      const { heading = name, headingWidth, right } = looks[column];
      return html`<th scope="col" class=${right ? "n" : ""}><div style=${{ width: headingWidth }}>${heading}</div></th>`;
    })}${short && html`<td class="rest" />`}</tr>`;

/** `start` is the month a calendar opens at, if its cell is blank. */
function Row({ row, looks, columns, short, on, start, hover, onPick, onType, actions, onOpen }) {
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
        data-row=${id} onPointerMove=${hover.over} onPointerLeave=${hover.leave}
        onClick=${(event) => onOpen({ id, pill: event.currentTarget })}>
        <span class=${`dot ${colour}`} aria-hidden="true" />${status}${extra}<${Icon} name=${explains ? "info" : "down"} size="14" /></button></td>
      ${columns.map(({ column, name, options, of_invoice: ofInvoice }) => {
        const { heading, headingWidth, right, ...look } = looks[column];
        if (row.alone && ofInvoice) return html`<td key=${column}><span class="fixed">${cells[column]}</span></td>`;
        return html`<td key=${column} class=${right ? "n" : ""}><${Cell} ...${look} id=${cellId(id, column)} label=${`${name} ${who}`} value=${cells[column]}
          bad=${wrong.includes(column)} options=${options.length ? options : null} offered=${optionsFor(row, actions(id), column)} start=${start} last=${today()} onSave=${(typed) => onType(id, column, typed)} /></td>`;
      })}
      ${short && html`<td class="rest" />`}
    </tr>`;
}
