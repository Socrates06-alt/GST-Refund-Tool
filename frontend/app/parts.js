// The parts every screen is made of
import { Problem } from "./api.js";
import { html, useEffect, useLayoutEffect, useRef, useState } from "./lib.js";
import { places } from "./places.js";
import { monthName, monthsBetween, thisMonth } from "./write.js";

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
      <main class="card empty wrong"><strong>${name}</strong>${line}
        <div style="margin-top: 20px"><a class="b dark" href=${places.clients()}>Go to Clients</a></div>
      </main>
    </div>`;
}

// --- Icons ---------------------------------------------------------------------------------

const ICONS = {
  plus: "M8 3v10M3 8h10",
  bin: "M2.5 4.5h11M6 4.5V3h4v1.5M4 4.5l.6 8.5h6.8l.6-8.5M6.7 7v3.7M9.3 7v3.7",
  upload: "M8 10.5V3M5 5.8L8 3l3 2.8M3 10.5V13h10v-2.5",
  download: "M8 3v7.5M5 7.7l3 2.8 3-2.8M3 10.5V13h10v-2.5",
  undo: "M6 3L3 6l3 3M3 6h6.5a3.5 3.5 0 010 7H7",
  next: "M3 8h10M9 4l4 4-4 4",
  back: "M13 8H3M7 4L3 8l4 4",
  down: "M4 6.2l4 4 4-4",
  tick: "M3 8.5l3.3 3.3L13 5",
  info: "M8 7.4v3.9M8 4.7v.1M8 1.8a6.2 6.2 0 100 12.4A6.2 6.2 0 008 1.8z",
  warning: "M8 4.5v4.2M8 11.3v.1M8 1.8a6.2 6.2 0 100 12.4A6.2 6.2 0 008 1.8z",
  search: "M7 2.5a4.5 4.5 0 100 9 4.5 4.5 0 000-9zM10.4 10.4L13.5 13.5",
};
export const Icon = ({ name, size = 16 }) => html`<svg aria-hidden="true" width=${size} height=${size} viewBox="0 0 16 16" fill="none"
  stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" style="flex: none"><path d=${ICONS[name]} /></svg>`;

// --- Top of a screen -----------------------------------------------------------------------

const STEPS = ["Files", "Review", "Export"];

/** How far the claim is. `links` has the address of each step that can be gone back to. */
const Steps = ({ now, links = {} }) => html`
  <ol class="steps" aria-label="Steps of the claim">${STEPS.map((name, n) => {
    const done = n < STEPS.indexOf(now);
    const inside = html`<span class="number">${done ? html`<${Icon} name="tick" size="12" />` : n + 1}</span>${name}`;
    return html`<li class=${done ? "done" : name === now ? "now" : ""} aria-current=${name === now ? "step" : null}>
      ${done && links[name] ? html`<a class="group" href=${links[name]}>${inside}</a>` : inside}</li>`;
  })}</ol>`;

/**
 * `path` is where the client is: [name, address] for each step before this screen.
 * `step` is the step of the claim, if it's one.
 */
export function Top({ title, path = [], here, step, links, children }) {
  return html`
    <header class="top">
      ${here && html`<div class="bar">
        <nav aria-label="Where you are">${path.map(([name, place]) => html`<a href=${place}>${name}</a> / `)}${here}</nav>
        ${step && html`<${Steps} now=${step} links=${links} />`}
      </div>`}
      <div class="bar">
        <h1>${title}</h1>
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
 * The first of a row's errors, or a status. The icon opens what each error means and what to do.
 * Each cell of the row says its column in data-field, to go to it from there.
 */
export function Status({ errors = [], text }) {
  const button = useRef();
  const [open, setOpen] = useState(false);
  if (!errors.length) return html`<${Pill} colour=${STATUS_COLOURS[text]} text=${text} />`;
  const more = errors.length > 1 ? ` +${errors.length - 1}` : "";
  const goTo = (field) => {
    const cell = field && button.current.closest("tr").querySelector(`[data-field="${field}"] .f`);
    setOpen(false);
    (cell || button.current).focus();
  };
  return html`
    <button type="button" ref=${button} class="pill red" aria-haspopup="true" onClick=${() => setOpen(true)}>
      <span class="dot red" aria-hidden="true" />${errors[0].name}${more}<${Icon} name="info" size="14" /></button>
    ${open && html`<${Pop} label=${errors[0].name} anchor=${button.current} onClose=${() => setOpen(false)}
      items=${errors.map((error) => ({ ...explained(error), dot: "red", go: () => goTo(error.field) }))} />`}`;
}

/** An error or a note, as an item of a Pop: its name, what it means and what to do. */
export const explained = ({ name, why, line }) => ({ text: name, sub: why, then: line });

/** A bin. `label` says what it removes. */
export const Remove = ({ label, onClick, disabled }) => html`
  <button type="button" class="x" aria-label=${label} title=${label} onClick=${onClick} disabled=${disabled}><${Icon} name="bin" /></button>`;

export const Search = ({ label, value, onInput }) => html`
  <div class="search"><${Icon} name="search" />
    <input type="search" aria-label=${label} placeholder=${label} value=${value} onInput=${(event) => onInput(event.target.value)} />
  </div>`;

/** Buttons of which one is picked. Each tab: { name, count, dot }. */
export const Tabs = ({ label, tabs, picked, onPick }) => html`
  <div class="tabs" role="group" aria-label=${label}>
    ${tabs.map(({ name, count, dot }) => html`
      <button type="button" aria-pressed=${name === picked} onClick=${() => onPick(name)}>
        ${dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}${name} <span class="count">${count}</span>
      </button>`)}
  </div>`;

/** A button that opens the computer's own file picker. `label` is its full name, if `children` is short. */
export function FileButton({ label, many = false, onFiles, disabled, children }) {
  const input = useRef();
  const picked = () => {
    const files = [...input.current.files];
    input.current.value = ""; // so the same file can be picked again
    if (files.length) onFiles(files);
  };
  return html`
    <input ref=${input} type="file" accept=".xlsx,.xls,.xlsm" multiple=${many} hidden onChange=${picked} />
    <button type="button" class="b" aria-label=${label} disabled=${disabled} onClick=${() => input.current.click()}><${Icon} name="upload" />${children}</button>`;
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
      class=${`f pick${bad ? " bad" : ""}${shown ? " shown" : ""}`} style=${{ width, minWidth: width }} onClick=${() => setOpen(true)} onKeyDown=${keys}>
      <span class=${text ? "" : "none"}>${text || "Pick one"}</span><${Icon} name="down" size="14" /></button>
    ${open && html`<${Pop} anchor=${button.current} choices onClose=${() => setOpen(false)}
      items=${all.map((option) => ({ text: option.text, picked: option.value === value, go: () => pick(option.value) }))} />`}`;
}

/** Every month since GST began, the newest first. */
const ALL_MONTHS = monthsBetween("072017", thisMonth()).reverse().map((month) => ({ value: month, text: monthName(month) }));

/** `months` is { first, last }. `onPick` gets "first" or "last", and the month. */
export function MonthRange({ months, error, disabled, onPick }) {
  const box = (name, label) => html`<span class="month"><span aria-hidden="true">${label.split(" ")[0]}</span><${Select} label=${label} bad=${error} disabled=${disabled} shown width="170px" options=${ALL_MONTHS} value=${months[name]} onPick=${(month) => onPick(name, month)} /></span>`;
  return html`${box("first", "From month")}${box("last", "To month")}`;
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
  if (options) return html`<${Select} ...${{ id, label, bad, shown, width, options }} value=${typed ?? value} onPick=${save} />`;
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

// --- A list that opens under a button ------------------------------------------------------

/**
 * Opens under `anchor`. Each item: { text, sub, dot, picked, go }. With `choices` it's the list of a dropdown.
 * Escape, a click elsewhere, or the anchor moving away closes it.
 */
export function Pop({ title, label = title, anchor, items, choices, onClose }) {
  const list = useRef();
  const letters = useRef({ typed: "", at: 0 });
  const [under] = useState(() => anchor.getBoundingClientRect());
  useLayoutEffect(() => {
    const box = list.current;
    box.style.left = `${Math.max(12, Math.min(under.left, innerWidth - box.offsetWidth - 12))}px`;
    const first = box.querySelector("[aria-selected=true]") ?? box.querySelector("button");
    first?.focus({ preventScroll: true });
    if (first) box.scrollTop = first.offsetTop - box.clientHeight / 2;
  }, []);
  useEffect(() => {
    const moved = () => {
      const { top, left } = anchor.getBoundingClientRect();
      if (top !== under.top || left !== under.left) onClose();
    };
    addEventListener("scroll", moved, true);
    addEventListener("resize", moved);
    return () => { removeEventListener("scroll", moved, true); removeEventListener("resize", moved); };
  });
  const below = innerHeight - under.bottom - 18;
  const place = below >= 260 || below >= under.top
    ? { top: `${under.bottom + 4}px`, maxHeight: `${Math.min(400, below)}px` }
    : { bottom: `${innerHeight - under.top + 4}px`, maxHeight: `${Math.min(400, under.top - 18)}px` };
  const keys = (event) => {
    const all = [...list.current.querySelectorAll("button")];
    const at = all.indexOf(document.activeElement);
    const { key } = event;
    let next;
    if (key === "Escape" || key === "Tab") { onClose(); anchor.focus(); }
    else if (key === "ArrowDown") next = all[(at + 1) % all.length];
    else if (key === "ArrowUp") next = all[(at - 1 + all.length) % all.length];
    else if (key === "Home") next = all[0];
    else if (key === "End") next = all.at(-1);
    else if (choices && key.length === 1 && key !== " ") {
      const recent = event.timeStamp - letters.current.at < 800 ? letters.current.typed : "";
      letters.current = { typed: recent + key.toLowerCase(), at: event.timeStamp };
      next = all.find((one) => one.textContent.trim().toLowerCase().startsWith(letters.current.typed));
      if (!next) return;
    } else return;
    event.preventDefault();
    event.stopPropagation();
    next?.focus();
  };
  return html`
    <button type="button" class="behind" aria-label="Close the list" tabindex="-1" onClick=${onClose} />
    <div class=${`pop${choices ? " choices" : ""}`} role=${choices ? "listbox" : "group"} aria-label=${label} ref=${list} onKeyDown=${keys}
      style=${{ minWidth: choices ? `${under.width}px` : null, ...place }}>
      ${title && html`<div>${title}</div>`}
      ${items.map(({ text, sub, then, dot, picked, go }) => html`
        <button type="button" class=${dot === "red" ? "red" : null} role=${choices ? "option" : null} aria-selected=${choices ? Boolean(picked) : null} onClick=${go}>
          ${dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}
          ${choices ? html`${text}${picked && html`<${Icon} name="tick" size="14" />`}` : html`<span><strong>${text}</strong>${sub && html`<small>${sub}</small>`}${then && html`<small>${then}</small>`}</span>`}
        </button>`)}
    </div>`;
}
