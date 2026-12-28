// The parts every screen is made of
import { Problem } from "./api.js";
import { html, useEffect, useLayoutEffect, useRef, useState } from "./lib.js";
import { places } from "./places.js";

// --- Message at the bottom -----------------------------------------------------------------

let showMessage = () => {};
export const say = (text) => showMessage(text);

/** Shows what went wrong. A mistake in the screens themselves is written to the console too. */
export function sayProblem(error) {
  if (!(error instanceof Problem)) console.error(error);
  say(error instanceof Problem ? error.text : "Something went wrong. Refresh the page and try again");
}

export function Message() {
  const [text, setText] = useState("");
  const timer = useRef();
  useEffect(() => {
    showMessage = (next) => {
      clearTimeout(timer.current);
      setText(next);
      timer.current = setTimeout(() => setText(""), Math.max(4000, next.length * 80));
    };
  }, []);
  return html`<div class="message" role="status">${text}</div>`;
}

// --- Loading -------------------------------------------------------------------------------

/** Loads what a screen needs. Gives it, a way to set it, the problem if there was one, and a way to load again. */
export function useLoaded(load, needs) {
  const [state, setState] = useState({});
  const latest = useRef(0);
  const again = async () => {
    const mine = ++latest.current;
    try {
      const value = await load();
      if (mine === latest.current) setState({ value });
    } catch (problem) {
      if (!(problem instanceof Problem)) console.error(problem);
      if (mine === latest.current) setState({ problem });
    }
  };
  useEffect(() => {
    setState({});
    again();
    return () => { latest.current++; };
  }, needs);
  return { ...state, set: (value) => setState({ value }), again };
}

/** Shown in place of a screen that couldn't be loaded. */
export function NoScreen({ problem }) {
  const { name, line } = problem.errors?.[0] ?? { name: "Something went wrong", line: "Refresh the page and try again" };
  return html`
    <div class="page narrow">
      <main class="card empty"><strong>${name}</strong>${line}
        <div style="margin-top: 20px"><a class="b dark" href=${places.clients()}>Go to Clients</a></div>
      </main>
    </div>`;
}

// --- Top of a screen -----------------------------------------------------------------------

/** `path` is where the client is: [name, address] for each step before this screen. */
export function Top({ title, path = [], here, children }) {
  return html`
    <header class="top">
      <div>
        ${here && html`<nav aria-label="Where you are">
          ${path.map(([name, place]) => html`<a href=${place}>${name}</a> / `)}${here}
        </nav>`}
        <h1>${title}</h1>
      </div>
      ${children && html`<div class="group">${children}</div>`}
    </header>`;
}

// --- Small parts ---------------------------------------------------------------------------

export function ErrorLine({ error }) {
  return error && html`<div class="error" role="alert"><b>${error.name}</b> <span class="line">${error.line}</span></div>`;
}

/** A label, its box and its error. `children` is the box. */
export function Field({ id, label, error, style, children }) {
  return html`<div class="field" style=${style}><label for=${id}>${label}</label>${children}<${ErrorLine} error=${error} /></div>`;
}

export const Pill = ({ colour = "", text }) => html`<span class=${`pill ${colour}`}><span class=${`dot ${colour}`} aria-hidden="true" />${text}</span>`;

const STATUS_COLOURS = { Exported: "green", Filed: "green", Ready: "green" };
/** An error in red with its line below, or a status. */
export const Status = ({ error, more = 0, text }) => (error
  ? html`<${Pill} colour="red" text=${error.name + (more ? ` +${more}` : "")} /><div class="line" style="margin-top: 4px">${error.line}</div>`
  : html`<${Pill} colour=${STATUS_COLOURS[text]} text=${text} />`);

export const Cross = ({ label, onClick, disabled }) => html`
  <button type="button" class="x" aria-label=${label} title=${label} onClick=${onClick} disabled=${disabled}>
    <svg aria-hidden="true" width="12" height="12" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M2 2l10 10M12 2L2 12" /></svg>
  </button>`;

export const Down = () => html`<svg aria-hidden="true" width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3.5l3 3 3-3" /></svg>`;

export const Search = ({ label, value, onInput }) => html`
  <label class="hidden" for="search">${label}</label>
  <input id="search" class="search" type="search" placeholder=${label} value=${value} onInput=${(event) => onInput(event.target.value)} />`;

/** Buttons of which one is picked. Each tab: { name, count, dot }. */
export const Tabs = ({ label, tabs, picked, onPick }) => html`
  <div class="group" role="group" aria-label=${label}>
    ${tabs.map(({ name, count, dot }) => html`
      <button type="button" class=${`b ${name === picked ? "dark" : ""}`} aria-pressed=${name === picked} onClick=${() => onPick(name)}>
        ${dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}${name} <span class="count">${count}</span>
      </button>`)}
  </div>`;

/** A button that opens the computer's own file picker. */
export function FileButton({ kind = "", many = false, onFiles, disabled, children }) {
  const input = useRef();
  const picked = () => {
    const files = [...input.current.files];
    input.current.value = ""; // so the same file can be picked again
    if (files.length) onFiles(files);
  };
  return html`
    <input ref=${input} type="file" accept=".xlsx,.xls,.xlsm" multiple=${many} hidden onChange=${picked} />
    <button type="button" class=${`b ${kind}`} disabled=${disabled} onClick=${() => input.current.click()}>${children}</button>`;
}

// --- A cell that's typed in ----------------------------------------------------------------

/**
 * What's typed stays until it's saved, even if the rest of the screen is drawn again meanwhile.
 * `onSave` is called when the client leaves the cell or presses Enter. It must give a promise.
 */
export function Cell({ id, label, value, bad, options, placeholder = "", inputmode = "text", width, shown, onSave }) {
  const [typed, setTyped] = useState(null);
  const saving = useRef(0);
  const save = async (text) => {
    const mine = ++saving.current;
    setTyped(text);
    try {
      await onSave(text);
    } finally {
      if (mine === saving.current) setTyped(null);
    }
  };
  const same = {
    id, "aria-label": label, "aria-invalid": Boolean(bad), value: typed ?? value,
    class: `f${bad ? " bad" : ""}${shown ? " shown" : ""}`, style: { width, minWidth: width },
  };
  if (options) {
    return html`<select ...${same} onChange=${(event) => save(event.target.value)}>
      <option value="">Pick one</option>${options.map((option) => html`<option value=${option}>${option}</option>`)}
    </select>`;
  }
  const keys = (event) => {
    if (event.key === "Enter") {
      if (bad && typed === null && value) save(value); // checked with the bill, and it's right
      event.target.blur();
    }
    if (event.key === "Escape") setTyped(null);
  };
  const left = () => {
    if (typed === null) return;
    if (typed === value && !bad) setTyped(null); // typing an unusual rate again confirms it
    else save(typed);
  };
  return html`<input ...${same} placeholder=${placeholder} inputmode=${inputmode} autocomplete="off" spellcheck=${false}
    onInput=${(event) => { saving.current++; setTyped(event.target.value); }} onBlur=${left} onKeyDown=${keys} />`;
}

// --- A table that can be very long ---------------------------------------------------------

const ROW = 65; // the height of a row, as in styles.css
const EXTRA = 8; // rows drawn above and below what's in view

/**
 * Draws only the rows in view, so 10,000 rows are as quick as 10. `row(n)` draws one.
 * `onView(first, last)` tells which are in view. `control.current(n)` brings a row into view.
 */
export function LongTable({ kind = "", rows, row, head, columns, onView, control, onScroll, style }) {
  const box = useRef();
  const [view, setView] = useState([0, 20]);
  const look = () => {
    const { scrollTop, clientHeight } = box.current;
    const first = Math.max(0, Math.floor(scrollTop / ROW) - EXTRA);
    const last = Math.ceil((scrollTop + clientHeight) / ROW) + EXTRA;
    if (first !== view[0] || last !== view[1]) setView([first, last]);
  };
  useLayoutEffect(look, [rows]);
  useEffect(() => {
    const watch = new ResizeObserver(() => look());
    watch.observe(box.current);
    return () => watch.disconnect();
  });
  const first = Math.min(view[0], Math.max(0, rows - 1));
  const last = Math.min(view[1], rows);
  useEffect(() => { onView?.(first, last); });
  if (control) {
    control.current = (n) => {
      const { scrollTop, clientHeight } = box.current;
      const top = n * ROW;
      if (top < scrollTop || top + 2 * ROW > scrollTop + clientHeight) box.current.scrollTop = Math.max(0, top - clientHeight / 3);
      look();
    };
  }
  const gap = (height) => height > 0 && html`<tr class="gap" aria-hidden="true"><td colspan=${columns} style=${{ height: `${height}px` }} /></tr>`;
  return html`
    <div class="scroll" ref=${box} onScroll=${() => { look(); onScroll?.(); }}>
      <table class=${`t ${kind}`} style=${style}>
        <thead>${head}</thead>
        <tbody>
          ${gap(first * ROW)}
          ${Array.from({ length: Math.max(0, last - first) }, (_, n) => row(first + n))}
          ${gap((rows - last) * ROW)}
        </tbody>
      </table>
    </div>`;
}

// --- A list that opens under a button ------------------------------------------------------

/** Each item: { text, sub, dot, go }. Escape, or a click elsewhere, closes it. */
export function Pop({ title, under, items, onClose }) {
  const list = useRef();
  useLayoutEffect(() => {
    list.current.querySelector("button")?.focus({ preventScroll: true });
  }, []);
  const left = Math.max(12, Math.min(under.left, innerWidth - 312));
  const below = innerHeight - under.bottom - 18;
  const place = below >= 260 || below >= under.top
    ? { top: `${under.bottom + 6}px`, maxHeight: `${Math.min(440, below)}px` }
    : { bottom: `${innerHeight - under.top + 6}px`, maxHeight: `${Math.min(440, under.top - 18)}px` };
  const keys = (event) => {
    if (event.key === "Escape") { event.preventDefault(); onClose(); }
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const all = [...list.current.querySelectorAll("button")];
    all[(all.indexOf(document.activeElement) + step + all.length) % all.length].focus();
  };
  return html`
    <button type="button" class="behind" aria-label="Close the list" tabindex="-1" onClick=${onClose} />
    <div class="pop" role="group" aria-label=${title} ref=${list} onKeyDown=${keys} style=${{ left: `${left}px`, ...place }}>
      <div>${title}</div>
      ${items.map(({ text, sub, dot, go }) => html`
        <button type="button" onClick=${go}>
          ${dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}
          <span><strong>${text}</strong>${sub && html`<small>${sub}</small>`}</span>
        </button>`)}
    </div>`;
}
