// The parts every screen is made of
import { Problem } from "./api.js";
import { Calendar } from "./calendar.js";
import { Icon } from "./icon.js";
import { html, useEffect, useLayoutEffect, useRef, useState } from "./lib.js";
import { places } from "./places.js";
import { Pop, useHover } from "./pop.js";
import { showTour } from "./tour.js";
import { monthName, readDate, readMonth, today, writeDate } from "./write.js";

export { Icon, Pop };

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

/** On or off, remembered on this computer. Gives it, one to change it for now, and one to keep the change. */
export function useKept(name) {
  const [on, setOn] = useState(() => {
    try { return localStorage.getItem(name) === "on"; } catch { return false; } // the browser may not allow it
  });
  const keep = (next) => {
    setOn(next);
    try { localStorage.setItem(name, next ? "on" : "off"); } catch { /* it's only for now then */ }
  };
  return [on, setOn, keep];
}

/** Shown in place of a screen that couldn't be loaded. */
export function NoScreen({ problem }) {
  const { name, line } = problem.errors?.[0] ?? { name: "Something went wrong", line: "Refresh the page and try again" };
  return html`
    <div class="page narrow">
      <main class="card empty wrong"><strong>${name}</strong>${line}
        <div style="margin-top: 20px"><a class="b dark" href=${places.clients()}>Go to Clients</a></div>
      </main>
    </div>`;
}

// --- Top of a screen -----------------------------------------------------------------------

const STEPS = ["Files", "Review", "Export"];

/** How far the claim is. `links` has the address of each step, as all of them open at any time, and `unfinished` those before this one without a tick. */
const Steps = ({ now, links, unfinished = [] }) => html`
  <ol class="steps" aria-label="Steps of the claim">${STEPS.map((name, n) => {
    const done = n < STEPS.indexOf(now);
    const inside = html`<span class="number">${done && !unfinished.includes(name) ? html`<${Icon} name="tick" size="12" />` : n + 1}</span>${name}`;
    return html`<li class=${done ? "done" : name === now ? "now" : ""} aria-current=${name === now ? "step" : null}>
      ${name !== now ? html`<a class="group" href=${links[name]}>${inside}</a>` : inside}</li>`;
  })}</ol>`;

/**
 * `path` is where the client is: [name, address] for each step before this screen.
 * `step` is the step of the claim, if it's one. `beside` comes after the title, and `children` at the end.
 */
export function Top({ title, path = [], here, step, links, unfinished, beside, children }) {
  return html`
    <header class="top">
      ${here && html`<div class="bar">
        <nav aria-label="Where you are">${path.map(([name, place]) => html`<a href=${place}>${name}</a> / `)}${here}</nav>
        ${step && html`<${Steps} now=${step} links=${links} unfinished=${unfinished} />`}
      </div>`}
      <div class="bar">
        <div class="title"><h1>${title}</h1>
          <button type="button" class="x help" aria-label="What each button does" title="What each button does" onClick=${showTour}><${Icon} name="help" /></button>${beside}</div>
        ${children && html`<div class="group">${children}</div>`}
      </div>
    </header>`;
}

// --- Small parts ---------------------------------------------------------------------------

export function ErrorLine({ error }) {
  return error && html`<div class="error" role="alert"><b>${error.name}.</b> ${error.line}</div>`;
}

/** A label, its box and its error. `children` is the box. */
export function Field({ id, label, error, style, children }) {
  return html`<div class="field" style=${style}><label for=${id}>${label}</label>${children}<${ErrorLine} error=${error} /></div>`;
}

export const Pill = ({ colour = "", text }) => html`<span class=${`pill ${colour}`}><span class=${`dot ${colour}`} aria-hidden="true" />${text}</span>`;

const STATUS_COLOURS = { Exported: "green", Filed: "green", Ready: "green" };
/**
 * The first of a row's errors, or a status, or what's wrong with a `file`, as its oval. Pointing at it, or a click, opens what each error means
 * and what to do. After a click it stays open.
 * Each cell of the row says its column in data-field, to go to it from there. `picks` are
 * buttons for the whole, each { text, go }.
 */
export function Status({ errors = [], text, file, picks = [] }) {
  const button = useRef();
  const [open, setOpen] = useState(""); // or "hover" or "click"
  const hover = useHover(() => setOpen("hover"), () => setOpen((now) => (now === "hover" ? "" : now)));
  if (!errors.length) return html`<${Pill} colour=${STATUS_COLOURS[text]} text=${text} />`;
  const more = errors.length > 1 ? ` +${errors.length - 1}` : "";
  const goTo = (field) => {
    const cell = field && button.current.closest("tr").querySelector(`[data-field="${field}"] .f`);
    setOpen("");
    (cell || button.current).focus();
  };
  return html`
    <button type="button" ref=${button} class=${file ? "file bad" : "pill red"} aria-label=${file && `${file}, ${errors[0].name}`} aria-haspopup="true" onPointerMove=${hover.over} onPointerLeave=${hover.leave}
      onClick=${() => { hover.clicked(button.current); setOpen(open === "click" ? "" : "click"); }}>
      ${file ? html`<span>${errors[0].name}</span>` : html`<span class="dot red" aria-hidden="true" />${errors[0].name}${more}`}<${Icon} name="info" size="14" /></button>
    ${open && html`<${Pop} title=${file} label=${errors[0].name} anchor=${button.current} beside hover=${open === "hover" ? hover : null} onClose=${() => setOpen("")}
      items=${[...errors.map((error) => ({ ...explained(error), dot: "red", go: () => goTo(error.field) })),
        { picks: picks.map(({ text: name, go }) => ({ text: name, go: () => { setOpen(""); go(); } })) }]} />`}`;
}

/** An error or a note, as an item of a Pop: its name, what it means and what to do. */
export const explained = ({ name, why, line }) => ({ text: name, sub: why, then: line });

/** A bin. `label` says what it removes. */
export const Remove = ({ label, tip, onClick, disabled }) => html`
  <button type="button" class="x" data-tip=${tip} aria-label=${label} title=${label} onClick=${onClick} disabled=${disabled}><${Icon} name="bin" /></button>`;

export const Search = ({ label, value, onInput }) => html`
  <div class="search"><${Icon} name="search" />
    <input type="search" aria-label=${label} placeholder=${label} value=${value} onInput=${(event) => onInput(event.target.value)} />
  </div>`;

/** Buttons of which one is picked. Each tab: { name, count, dot, tip }. `tip` is for the tour. */
export const Tabs = ({ label, tip, tabs, picked, onPick }) => html`
  <div class="tabs" role="group" aria-label=${label} data-tip=${tip}>
    ${tabs.map(({ name, count, dot, tip: ofTab }) => html`
      <button type="button" data-tip=${ofTab} aria-pressed=${name === picked} onClick=${() => onPick(name)}>
        ${dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}${name} <span class="count">${count}</span>
      </button>`)}
  </div>`;

const EXCEL = ".xlsx,.xls,.xlsm";
const PORTAL = ".json,.zip"; // as the portal gives a GSTR-1
const PDF = ".pdf"; // and a GSTR-3B
const ACCEPTS = { excel: EXCEL, portal: PORTAL, pdf: PDF, all: `${EXCEL},${PORTAL},${PDF}` };
/** The computer's own file picker: `input` is to be drawn, and `open` opens it. `takes` is "excel", "portal", "pdf" or "all". */
export function useFilePicker({ takes = "excel", many = false, onFiles }) {
  const box = useRef();
  const picked = () => {
    const files = [...box.current.files];
    box.current.value = ""; // so the same file can be picked again
    if (files.length) onFiles(files);
  };
  return { input: html`<input ref=${box} type="file" accept=${ACCEPTS[takes]} multiple=${many} hidden onChange=${picked} />`, open: () => box.current.click() };
}

/**
 * A button that opens the file picker. `label` is its full name, if `children` is short. Without children it's only its `icon`.
 */
export function FileButton({ label, tip, takes, many, kind = "b", icon = "upload", onFiles, disabled, children }) {
  const { input, open } = useFilePicker({ takes, many, onFiles });
  return html`
    ${input}
    <button type="button" class=${kind} data-tip=${tip} aria-label=${label} title=${children ? null : label} disabled=${disabled} onClick=${open}><${Icon} name=${icon} />${children}</button>`;
}

/** Takes files dropped anywhere, as the browser would open them instead. Gives whether some are held over the page. */
export function useDropped(onFiles, disabled) {
  const [over, setOver] = useState(false);
  const take = useRef();
  take.current = (files) => { if (files.length && !disabled) onFiles(files); };
  useEffect(() => {
    const moved = (event) => { event.preventDefault(); setOver(true); };
    const left = (event) => { if (!event.relatedTarget) setOver(false); };
    const dropped = (event) => { event.preventDefault(); setOver(false); take.current([...event.dataTransfer.files]); };
    const all = { dragover: moved, dragleave: left, drop: dropped };
    for (const [name, act] of Object.entries(all)) addEventListener(name, act);
    return () => { for (const [name, act] of Object.entries(all)) removeEventListener(name, act); };
  }, []);
  return over && !disabled;
}

// --- A dropdown ----------------------------------------------------------------------------

/** One of `options`, each a text or { value, text }. The arrow keys and the first letters work too. */
export function Select({ id, label, value, options, bad, shown, width, disabled, onPick }) {
  const button = useRef();
  const [open, setOpen] = useState(false);
  const all = options.map((option) => (option.text ? option : { value: option, text: option }));
  const text = all.find((option) => option.value === value)?.text ?? value;
  const pick = (picked) => { setOpen(false); button.current.focus(); if (picked !== value) onPick(picked); };
  const keys = (event) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    setOpen(true);
  };
  return html`
    <button type="button" ref=${button} id=${id} role="combobox" aria-haspopup="listbox" aria-expanded=${open} aria-label=${label} aria-invalid=${Boolean(bad)} disabled=${disabled}
      class=${`f pick${bad ? " bad" : ""}${shown ? " shown" : ""}`} style=${{ width, minWidth: width }} onClick=${() => setOpen(!open)} onKeyDown=${keys}>
      <span class=${text ? "" : "none"}>${text || "Pick one"}</span><${Icon} name="down" size="14" /></button>
    ${open && html`<${Pop} anchor=${button.current} choices onClose=${() => setOpen(false)}
      items=${all.map(({ value: one, text: name }) => ({ text: name, picked: one === value, go: () => pick(one) }))} />`}`;
}

/**
 * An icon that opens a list to tick several of. It's black while something is ticked. Each option:
 * { name, dot, count }. `every` is the line that clears them. `onPick` gets the names ticked.
 */
export function Filter({ label, tip, every, options, picked, onPick }) {
  const button = useRef();
  const [open, setOpen] = useState(false);
  const text = picked.join(", ") || every;
  const tick = (name) => onPick(picked.includes(name) ? picked.filter((one) => one !== name) : [...picked, name]);
  return html`
    <button type="button" ref=${button} data-tip=${tip} class=${`b only-icon${picked.length ? " dark" : ""}`} aria-haspopup="listbox" aria-expanded=${open} aria-label=${label} title=${text}
      disabled=${!options.length} onClick=${() => setOpen(!open)}><${Icon} name="filter" /><span class="hidden">${text}</span></button>
    ${open && html`<${Pop} anchor=${button.current} choices="several" yields onClose=${() => setOpen(false)}
      items=${[{ text: every, picked: !picked.length, go: () => onPick([]) },
        ...options.map(({ name, dot, count }) => ({ text: name, dot, count, picked: picked.includes(name), go: () => tick(name) }))]} />`}`;
}

/** A month, as 032025, picked from a calendar. It opens at `start` if there's none yet. */
export function MonthBox({ label, value, start, bad, disabled, onPick }) {
  const button = useRef();
  const [open, setOpen] = useState(false);
  const pick = (month) => {
    const picked = month.split("-").reverse().join("");
    setOpen(false);
    button.current.focus();
    if (picked !== value) onPick(picked);
  };
  return html`
    <button type="button" ref=${button} role="combobox" aria-haspopup="dialog" aria-expanded=${open} aria-label=${label} aria-invalid=${Boolean(bad)} disabled=${disabled}
      class=${`f pick shown${bad ? " bad" : ""}`} onClick=${() => setOpen(!open)}>
      <span class=${value ? "" : "none"}>${value ? monthName(value) : "Pick one"}</span><${Icon} name="calendar" /></button>
    ${open && html`<${Calendar} by="month" value=${readMonth(value)} start=${readMonth(start)} last=${today()} anchor=${button.current} onPick=${pick} onClose=${() => setOpen(false)} />`}`;
}

/** `months` is { first, last }. `onPick` gets "first" or "last", and the month. */
export function MonthRange({ months, error, disabled, onPick }) {
  const box = (name, label, other) => html`<span class="month"><span aria-hidden="true">${label.split(" ")[0]}</span><${MonthBox} label=${label} bad=${error} disabled=${disabled}
    value=${months[name]} start=${months[other]} onPick=${(month) => onPick(name, month)} /></span>`;
  return html`${box("first", "From month", "last")}${box("last", "To month", "first")}`;
}

// --- A cell that's typed in ----------------------------------------------------------------

/**
 * What's typed stays until it's saved, even if the rest of the screen is drawn again meanwhile.
 * `onSave` is called when the client leaves the cell or presses Enter. It must give a promise.
 * With `calendar`, "day" or "month", it can be picked too. That opens at `start` if the cell has none,
 * and stops at `last`.
 * With `offered`, it can be typed or picked: each is { text, sub, go }, as in a Pop.
 */
export function Cell({ id, label, value, bad, options, offered, calendar, start, last, placeholder = "", inputmode = "text", width, shown, disabled, onSave }) {
  const [typed, setTyped] = useState(null);
  const saving = useRef(0);
  const button = useRef();
  const [open, setOpen] = useState(false);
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
    id, disabled, "aria-label": label, "aria-invalid": Boolean(bad), value: typed ?? value,
    class: `f${bad ? " bad" : ""}${shown ? " shown" : ""}`, style: calendar || offered ? null : { width, minWidth: width },
  };
  if (options) return html`<${Select} ...${{ id, label, bad, shown, width, options }} value=${typed ?? value} onPick=${save} />`;
  const keys = (event) => {
    if (event.key === "Enter") {
      if (bad && typed === null && value) save(value); // checked with the bill, and it's right
      const { form } = event.target;
      event.target.blur();
      form?.requestSubmit(); // in a pop-up, it's the same as its Add button
    }
    if (event.key === "Escape") setTyped(null);
    if (offered && event.key === "ArrowDown") { event.preventDefault(); setOpen(true); }
  };
  const left = () => {
    if (typed === null) return;
    if (typed === value && !bad) setTyped(null); // typing an unusual rate again confirms it
    else save(typed);
  };
  const input = html`<input ...${same} placeholder=${placeholder} inputmode=${inputmode} autocomplete="off" spellcheck=${false}
    onInput=${(event) => { saving.current++; setTyped(event.target.value); }} onFocus=${() => setOpen(false)} onBlur=${left} onKeyDown=${keys} />`;
  if (offered) {
    return html`
      <span class="boxed" style=${{ width, minWidth: width }}>${input}
        <button type="button" ref=${button} class="round" aria-label=${`Choices, ${label}`} aria-haspopup="listbox" aria-expanded=${open} disabled=${disabled} onClick=${() => setOpen(!open)}><${Icon} name="down" size="14" /></button>
        ${open && html`<${Pop} anchor=${button.current.parentElement} choices onClose=${() => setOpen(false)}
          items=${offered.map((one) => ({ ...one, go: () => { setOpen(false); setTyped(null); one.go(); } }))} />`}
      </span>`;
  }
  if (!calendar) return input;
  const read = calendar === "day" ? readDate : readMonth;
  const pick = (picked) => {
    setOpen(false);
    button.current.focus();
    if (picked !== read(typed ?? value)) save(writeDate(picked));
  };
  return html`
    <span class="boxed" style=${{ width, minWidth: width }}>${input}
      <button type="button" ref=${button} class="round" aria-label=${`Calendar, ${label}`} aria-haspopup="dialog" aria-expanded=${open} disabled=${disabled} onClick=${() => setOpen(!open)}><${Icon} name="calendar" /></button>
      ${open && html`<${Calendar} by=${calendar} value=${read(typed ?? value)} start=${start} last=${last} anchor=${button.current.parentElement} onPick=${pick} onClose=${() => setOpen(false)} />`}
    </span>`;
}

// --- A table that can be very long ---------------------------------------------------------

const ROW = 56; // the height of a row, as in styles.css
const EXTRA = 8; // rows drawn above and below what's in view

/**
 * Draws only the rows in view, so 10,000 rows are as quick as 10. `row(n)` draws one.
 * `onView(first, last)` tells which are in view. `control.current(n)` brings a row into view.
 */
export function LongTable({ kind = "", rows, row, head, columns, onView, control, style }) {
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
  const gap = (place, height) => height > 0 && html`<tr key=${place} class="gap" aria-hidden="true"><td colspan=${columns} style=${{ height: `${height}px` }} /></tr>`;
  return html`
    <div class="scroll" ref=${box} onScroll=${look}>
      <table class=${`t ${kind}`} style=${style}>
        <thead>${head}</thead>
        <tbody>
          ${gap("above", first * ROW)}
          ${Array.from({ length: Math.max(0, last - first) }, (_, n) => row(first + n))}
          ${gap("below", (rows - last) * ROW)}
        </tbody>
      </table>
    </div>`;
}
