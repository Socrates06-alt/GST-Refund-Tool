// Screen 3: New claim
import { api } from "../api.js";
import { html, useEffect, useState } from "../lib.js";
import { Icon, NoScreen, Top, sayProblem, useLoaded } from "../parts.js";
import { go, places } from "../places.js";
import { readDate, writeDate } from "../write.js";

const SHORT = { "Already claimed": "Claimed", "Too early": "Closed", "Future month": "Not yet" };
const YEAR = 12;

export function NewClaim({ client }) {
  const path = `/clients/${client}`;
  const loaded = useLoaded(async () => {
    const [about, calendar] = await Promise.all([api.get(path), api.get(`${path}/claims/calendar`)]);
    return { about, calendar };
  }, []);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value) return html`<div class="page narrow" />`;
  return html`<${Months} client=${client} path=${path} ...${loaded.value} />`;
}

function Months({ client, path, about, calendar }) {
  const years = calendar.length / YEAR;
  const [year, setYear] = useState(() => {
    const free = calendar.findLastIndex((month) => !month.closed);
    return free < 0 ? years - 1 : Math.floor(free / YEAR);
  });
  const [from, setFrom] = useState(null); // places in the calendar
  const [to, setTo] = useState(null);
  const [error, setError] = useState(null);
  const [due, setDue] = useState("");
  const [limit, setLimit] = useState(null);
  const [starting, setStarting] = useState(false);
  const picked = from !== null;
  const first = picked && calendar[from];

  // The last day to claim, for the due date shown
  useEffect(() => {
    if (!first) return undefined;
    let wanted = true;
    api.post(`${path}/claims/time-limit`, { month: first.month, due_date: due || null }).then((found) => wanted && setLimit(found), sayProblem);
    return () => { wanted = false; };
  }, [from, due]);

  const pick = (n) => {
    setError(null);
    let [a, b] = [n, n];
    if (picked && from === to && n !== from) [a, b] = [Math.min(from, n), Math.max(from, n)];
    const closed = calendar.slice(a, b + 1).find((month) => month.closed);
    if (closed) return setError(closed.closed);
    if (a !== from) { setDue(calendar[a].due_date); setLimit(null); }
    setFrom(a);
    setTo(b);
    return undefined;
  };
  const start = async () => {
    setStarting(true);
    const months = { first: first.month, last: calendar[to].month };
    const changed = due === first.due_date ? {} : { due_dates: { [first.month]: due || null } };
    try {
      const claim = await api.post(`${path}/claims`, { ...months, ...changed });
      go(places.upload(client, claim.id));
    } catch (problem) {
      setStarting(false);
      if (problem.status === 422) setError(problem.errors[0]);
      else sayProblem(problem);
    }
  };

  const shown = error ?? (picked ? limit?.error : null);
  const inYear = calendar.slice(year * YEAR, (year + 1) * YEAR);
  const turn = (by) => { setYear(year + by); setError(null); };
  const chosen = !picked ? "No month chosen" : from === to ? first.name : `${first.name} to ${calendar[to].name}`;
  return html`
    <div class="page narrow">
      <${Top} title="Which months?" path=${[["Clients", places.clients()], [about.name, places.client(client)]]} here="New claim" step="Months"
        lead="Click a month. For several months, click the first and then the last." />
      <main class="card padded" style="display: flex; flex-direction: column; gap: 24px">
        <div class="bar" style="flex-wrap: nowrap">
          <button type="button" class="b" aria-label="Earlier year" disabled=${year === 0} onClick=${() => turn(-1)}><${Icon} name="left" /></button>
          <h2>${inYear[0].month.slice(2)}-${inYear[YEAR - 1].month.slice(4)}</h2>
          <button type="button" class="b" aria-label="Later year" disabled=${year === years - 1} onClick=${() => turn(1)}><${Icon} name="right" /></button>
        </div>
        <div class="months">${inYear.map((month, k) => {
          const n = year * YEAR + k;
          const on = picked && n >= from && n <= to;
          const note = !on ? (month.closed ? SHORT[month.closed.name] ?? month.closed.name : "Free")
            : from === to ? "Chosen" : n === from ? "From" : n === to ? "To" : "Included";
          return html`<button type="button" key=${month.month} class=${`month${on ? " on" : month.closed ? " closed" : ""}`} aria-pressed=${on} onClick=${() => pick(n)}>
            <strong>${month.name}</strong><small>${note}</small></button>`;
        })}</div>
        <div aria-live="polite" class="stack" style="min-height: 40px; gap: 8px">
          ${shown && html`<div class="error" style="margin: 0"><b>${shown.name}</b> <span class="soft">${shown.line}</span></div>`}
          ${picked && html`<div class="group" style="gap: 8px 12px">
            <label for="due" class="soft">3B due date of ${first.name}</label>
            <input id="due" key=${first.month} class=${`f${limit?.error ? " bad" : ""}`} style="width: 150px" inputmode="numeric" autocomplete="off" placeholder="dd-mm-yyyy"
              defaultValue=${writeDate(first.due_date)} onInput=${(event) => { setError(null); setLimit(null); setDue(readDate(event.target.value)); }} />
            ${limit?.last_day && html`<span class="soft">Claim by ${writeDate(limit.last_day)}</span>`}
          </div>`}
        </div>
      </main>
      <div class="bar"><strong style="font: var(--strong-18)">${chosen}</strong>
        <button type="button" class="b dark" disabled=${!picked || !limit || limit.error || starting} onClick=${start}>Continue<${Icon} name="next" /></button></div>
    </div>`;
}
