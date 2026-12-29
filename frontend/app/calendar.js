// The calendar, to pick a day or a month. A day is 2025-03-04 and a month is 2025-03
import { Icon } from "./icon.js";
import { html, useLayoutEffect, useRef, useState } from "./lib.js";
import { Float } from "./pop.js";
import { MONTHS, today } from "./write.js";

const FIRST = "2017-07-01"; // when GST began
const WEEK = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];

/** The day this many days or months later. The 31st becomes the last day of a shorter month. */
function later(day, { days = 0, months = 0 }) {
  const [year, month, date] = day.split("-").map(Number);
  const most = new Date(Date.UTC(year, month + months, 0)).getUTCDate();
  return new Date(Date.UTC(year, month - 1 + months, Math.min(date, most) + days)).toISOString().slice(0, 10);
}

/**
 * `by` is "day" or "month". It opens at `value`, or else at `start`, or else today.
 * Nothing before GST or after `last` can be picked. The month and the year above the days open the
 * months of that year, and all the years.
 */
export function Calendar({ by, value, start, last, anchor, onPick, onClose }) {
  const box = useRef();
  const follow = useRef(true); // if the keys go to the day once it's drawn
  const within = (day) => (day < FIRST ? FIRST : last && day > last ? last : day);
  const [at, setAt] = useState(() => within(`${value || start || today()}-01`.slice(0, 10)));
  const main = by === "day" ? "days" : "months";
  const [view, setView] = useState(main); // "days" of a month, "months" of a year, or "years"
  useLayoutEffect(() => {
    if (follow.current || document.activeElement.disabled) box.current.querySelector(".cells [tabindex='0']")?.focus({ preventScroll: true });
    follow.current = false;
  });

  const [year, month] = at.split("-");
  // How many months it moves to the next cell, for days none, to the next row, and to the next page
  const [step, row, page] = { days: [0, 0, 1], months: [1, 3, 12], years: [12, 36, 36] }[view];
  const outside = (day, length) => day.slice(0, length) < FIRST.slice(0, length) || Boolean(last && day.slice(0, length) > last.slice(0, length));
  const go = (by) => setAt(within(later(at, by)));
  const show = (day, next = view) => { follow.current = true; setAt(within(day)); setView(next); };
  const keys = ({ key, shiftKey }) => {
    const [way, by] = { ArrowLeft: [-1, "cell"], ArrowRight: [1, "cell"], ArrowUp: [-1, "row"], ArrowDown: [1, "row"], PageUp: [-1, "page"], PageDown: [1, "page"] }[key] ?? [];
    if (by === "page") show(later(at, { months: way * page }));
    else if (by && view === "days") show(later(at, { days: way * (by === "row" ? 7 : 1) }));
    else if (by) show(later(at, { months: way * (by === "row" ? row : step) }));
    else if (key === "Tab") {
      const all = [...box.current.querySelectorAll("button:not(:disabled):not([tabindex='-1'])")];
      all.at((all.indexOf(document.activeElement) + (shiftKey ? -1 : 1)) % all.length).focus();
    } else return false;
    return true;
  };

  const arrow = (icon, label, by) => html`<button type="button" class="round" aria-label=${label} disabled=${outside(later(at, { months: by }), view === "days" ? 7 : 4)}
    onClick=${() => go({ months: by })}><${Icon} name=${icon} /></button>`;
  const cell = (one, text, label, style) => html`<button key=${one} type="button" aria-label=${label} aria-pressed=${value?.slice(0, one.length) === one}
    class=${today().startsWith(one) ? "now" : null} style=${style} disabled=${outside(one, one.length)} tabindex=${at.startsWith(one) ? 0 : -1}
    onClick=${() => pick(one)}>${text}</button>`;
  const name = (text, label, next) => html`<button type="button" class="name" aria-label=${label} aria-expanded=${view === next} onClick=${() => show(at, view === next ? main : next)}>${text}<${Icon} name="down" size="14" /></button>`;
  /** A year or a month above goes back to what's being picked. */
  const pick = (one) => {
    if (view === main) onPick(one);
    else show(later(at, { months: view === "years" ? (one - year) * 12 : one.slice(5) - month }), main); // the same day of it
  };
  const two = (number) => String(number).padStart(2, "0");
  const first = Number(FIRST.slice(0, 4));
  const until = Math.max(Number((last ?? later(today(), { months: 12 })).slice(0, 4)), Number(year));
  const years = Array.from({ length: until - first + 1 }, (_, n) => String(first + n));
  const days = Number(later(`${year}-${month}-01`, { months: 1, days: -1 }).slice(8));
  const column = new Date(`${year}-${month}-01`).getUTCDay() + 1;
  return html`
    <${Float} box=${box} kind="calendar" role="dialog" label="Calendar" anchor=${anchor} onKeys=${keys} onClose=${onClose}>
      <div class="over-cells">
        ${view === "years" ? html`<span />` : arrow("left", view === "months" ? "Earlier year" : "Earlier month", -page)}
        <div class="group" style="gap: 0">
          ${main === "days" && view !== "years" && name(MONTHS[month - 1], `${MONTHS[month - 1]}, pick another month`, "months")}
          ${name(year, `${year}, pick another year`, "years")}
        </div>
        ${view === "years" ? html`<span />` : arrow("right", view === "months" ? "Later year" : "Later month", page)}
      </div>
      ${view === "years" && html`<div key="years" class="cells wide">${years.map((one) => cell(one, one, one))}</div>`}
      ${view === "months" && html`<div key="months" class="cells wide">${MONTHS.map((one, n) => cell(`${year}-${two(n + 1)}`, one.slice(0, 3), `${one} ${year}`))}</div>`}
      ${view === "days" && html`<div key="days" class="cells">${WEEK.map((one) => html`<span aria-hidden="true">${one}</span>`)}
        ${Array.from({ length: days }, (_, n) => cell(`${year}-${month}-${two(n + 1)}`, n + 1, `${n + 1} ${MONTHS[month - 1]} ${year}`, n ? null : { gridColumnStart: column }))}</div>`}
    <//>`;
}
