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
 * Nothing before GST or after `last` can be picked.
 */
export function Calendar({ by, value, start, last, anchor, onPick, onClose }) {
  const box = useRef();
  const follow = useRef(true); // if the keys go to the day once it's drawn
  const within = (day) => (day < FIRST ? FIRST : last && day > last ? last : day);
  const [at, setAt] = useState(() => within(`${value || start || today()}-01`.slice(0, 10)));
  const [months, setMonths] = useState(by === "month"); // shows the months of a year, not the days of a month
  useLayoutEffect(() => {
    if (follow.current || document.activeElement.disabled) box.current.querySelector(".cells [tabindex='0']")?.focus({ preventScroll: true });
    follow.current = false;
  });

  const [year, month] = at.split("-");
  const name = MONTHS[month - 1];
  const page = months ? 12 : 1; // how many months the arrows move
  const outside = (day, length) => day.slice(0, length) < FIRST.slice(0, length) || Boolean(last && day.slice(0, length) > last.slice(0, length));
  const go = (by) => setAt(within(later(at, by)));
  const show = (day, asMonths) => { follow.current = true; setAt(within(day)); setMonths(asMonths); };
  const keys = ({ key, shiftKey }) => {
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: months ? -3 : -7, ArrowDown: months ? 3 : 7 }[key];
    if (step) show(later(at, months ? { months: step } : { days: step }), months);
    else if (key === "PageUp" || key === "PageDown") show(later(at, { months: key === "PageUp" ? -page : page }), months);
    else if (key === "Tab") {
      const all = [...box.current.querySelectorAll("button:not(:disabled):not([tabindex='-1'])")];
      all.at((all.indexOf(document.activeElement) + (shiftKey ? -1 : 1)) % all.length).focus();
    } else return false;
    return true;
  };

  const arrow = (icon, label, by) => html`<button type="button" class="round" aria-label=${label} disabled=${outside(later(at, { months: by }), months ? 4 : 7)}
    onClick=${() => go({ months: by })}><${Icon} name=${icon} /></button>`;
  const cell = (one, text, label, style) => html`<button key=${one} type="button" aria-label=${label} aria-pressed=${value?.slice(0, one.length) === one}
    class=${today().startsWith(one) ? "now" : null} style=${style} disabled=${outside(one, one.length)} tabindex=${at.startsWith(one) ? 0 : -1}
    onClick=${() => (months && by === "day" ? show(`${one}-01`, false) : onPick(one))}>${text}</button>`;
  const two = (number) => String(number).padStart(2, "0");
  const days = Number(later(`${year}-${month}-01`, { months: 1, days: -1 }).slice(8));
  const column = new Date(`${year}-${month}-01`).getUTCDay() + 1;
  return html`
    <${Float} box=${box} kind="calendar" role="dialog" label="Calendar" anchor=${anchor} onKeys=${keys} onClose=${onClose}>
      <div class="over-cells">
        ${arrow("left", months ? "Earlier year" : "Earlier month", -page)}
        ${months
          ? html`<strong aria-live="polite">${year}</strong>`
          : html`<button type="button" class="name" aria-label=${`${name} ${year}, pick another month`} onClick=${() => show(at, true)}>${name} ${year}<${Icon} name="down" size="14" /></button>`}
        ${arrow("right", months ? "Later year" : "Later month", page)}
      </div>
      ${months
        ? html`<div key="months" class="cells of-months">${MONTHS.map((one, n) => cell(`${year}-${two(n + 1)}`, one.slice(0, 3), `${one} ${year}`))}</div>`
        : html`<div key="days" class="cells">${WEEK.map((one) => html`<span aria-hidden="true">${one}</span>`)}
            ${Array.from({ length: days }, (_, n) => cell(`${year}-${month}-${two(n + 1)}`, n + 1, `${n + 1} ${name} ${year}`, n ? null : { gridColumnStart: column }))}</div>`}
    <//>`;
}
