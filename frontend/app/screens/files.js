// Screen 3: New claim. Its months, and a place to upload each file
import { api, Problem } from "../api.js";
import { html, useEffect, useRef, useState } from "../lib.js";
import { Cell, ErrorLine, FileButton, Icon, MonthRange, NoScreen, Remove, Top, sayProblem, useDropped, useLoaded } from "../parts.js";
import { go, places } from "../places.js";
import { monthName, monthsBetween, readDate, readMonth, writeDate } from "../write.js";
import { pathOf } from "./claim.js";

const TWO_B = "GSTR-2B";
const GSTR_1 = "GSTR-1";
const REGISTERS = ["Purchase register", "Sales register"];
// What each month needs: its short name, the files its place takes, and where the screen says it's missing
const OF_MONTH = { [TWO_B]: { short: "2B", takes: "excel", missing: "missing" }, [GSTR_1]: { short: "GSTR-1", takes: "portal", missing: "gstr_1_missing" } };

/** `claim` is its number, or nothing if it's new. */
export function Files({ client, claim }) {
  const loaded = useLoaded(async () => {
    const [about, next, screen] = await Promise.all([
      api.get(`/clients/${client}`),
      api.get(`/clients/${client}/claims/next`),
      claim && api.get(`/clients/${client}/claims/${claim}/files`),
    ]);
    return { about, next: next.month, screen };
  }, []);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value) return html`<div class="page narrow" />`;
  return html`<${Screen} client=${client} ...${loaded.value} />`;
}

function Screen({ client, about, next, screen: first }) {
  const [screen, setScreen] = useState(first);
  const [picked, setPicked] = useState({ first: next, last: next }); // shown until the claim has months
  const [monthsError, setMonthsError] = useState(null);
  const [working, setWorking] = useState([]); // files being read: { key, name, step, insteadOf, month, kind }
  const [filling, setFilling] = useState("");
  const number = useRef(first?.claim.id);
  const hasMonths = useRef(Boolean(first?.months.length));
  const latest = useRef(0);
  const turn = useRef(Promise.resolve()); // files are read one after another
  const claim = screen?.claim;
  const locked = Boolean(claim) && claim.status !== "Draft";
  const pathNow = () => `/clients/${client}/claims/${number.current}`;

  /** A claim is made with its first file or its months, so opening this screen alone leaves nothing behind. */
  const makeClaim = async (months) => {
    number.current = (await api.post(`/clients/${client}/claims`, months)).id;
    history.replaceState(null, "", places.files(client, number.current));
  };
  const saveMonths = async (months) => {
    if (number.current) await api.put(`${pathNow()}/months`, months);
    else await makeClaim(months);
    hasMonths.current = true;
  };
  /** If one month passes the other, both become that month. */
  const pickMonth = async (name, month) => {
    const { first: from, last: to } = { ...shown, [name]: month };
    const months = !from || !to || monthsBetween(from, to).length === 0 ? { first: month, last: month } : { first: from, last: to };
    setPicked(months);
    try {
      await saveMonths(months);
      setScreen(await api.get(`${pathNow()}/files`));
      setMonthsError(null);
    } catch (problem) {
      if (problem instanceof Problem && problem.status === 422) setMonthsError({ ...problem.errors[0], months });
      else sayProblem(problem);
    }
  };
  const read = async (file, { key, insteadOf, month, kind }) => {
    const tell = (step) => setWorking((now) => now.map((one) => (one.key === key ? { ...one, step: step || "Reading the file" } : one)));
    try {
      tell("Sending the file");
      if (month && !hasMonths.current) await saveMonths(picked); // its place was of a month only suggested so far
      else if (!number.current) await makeClaim();
      const job = await api.sendFile(`${pathNow()}/files`, file, { ...(insteadOf && { instead_of: insteadOf }), ...(kind && { place: kind }) });
      await api.finish(pathNow(), job, tell);
      const now = await api.get(`${pathNow()}/files`);
      hasMonths.current = now.months.length > 0;
      setScreen(now);
      setMonthsError(null);
    } catch (problem) {
      sayProblem(problem);
    }
    setWorking((now) => now.filter((one) => one.key !== key));
  };
  /** `place` says where it was uploaded: the kind of file and the month its place is for, or { insteadOf }. */
  const upload = (files, place = {}) => {
    for (const file of files) {
      const one = { key: crypto.getRandomValues(new Uint32Array(2)).join(), name: file.name, step: "Waiting", ...place };
      setWorking((now) => [...now, one]);
      turn.current = turn.current.then(() => read(file, one));
    }
  };
  /** If more is done meanwhile, only the last answer is shown, so an earlier one doesn't undo it. */
  const act = async (work) => {
    const mine = ++latest.current;
    try {
      const now = await work();
      if (mine === latest.current) setScreen(now);
    } catch (problem) {
      sayProblem(problem);
      setScreen(await api.get(`${pathNow()}/files`));
    }
  };
  const remove = (file) => act(() => api.remove(`${pathNow()}/files/${file.id}`));
  const changeDue = (month, due) => act(() => api.put(`${pathNow()}/due-date`, { month, due_date: due }));
  const tick = (name, ticked) => {
    const ticks = { final_2b: screen.final_2b.ticked, registers_are_for_client: screen.registers_are_for_client.ticked, [name]: ticked };
    setScreen({ ...screen, [name]: { ...screen[name], ticked } });
    return act(() => api.put(`${pathNow()}/ticks`, ticks));
  };
  const goOn = async () => {
    const review = places.review(client, number.current);
    if (!claim.needs_filling) return go(review);
    setFilling("Filling 1A");
    try {
      await api.finish(pathNow(), await api.post(`${pathNow()}/fill`), (step) => step && setFilling(step));
      go(review);
    } catch (problem) {
      sayProblem(problem);
      setFilling("");
    }
    return undefined;
  };

  const over = useDropped(upload, locked || Boolean(filling));
  const stopped = locked || Boolean(filling);
  const busy = stopped || working.length > 0;
  const months = screen?.months ?? [];
  const own = months.length ? { first: claim.first, last: claim.last } : picked;
  const shown = monthsError?.months ?? own;
  const wanted = months.length || !own.first ? months : monthsBetween(own.first, own.last).map((month) => ({ month }));
  return html`
    <div class="page narrow">
      <${Top} title=${claim?.title ?? "New claim"} path=${pathOf(client, about)} here=${months.length ? "Files" : "New claim"} step="Files">
        ${!locked && html`<${FileButton} tip="upload-files" takes="both" many disabled=${stopped} onFiles=${(files) => upload(files)}>Upload files<//>`}
      <//>
      <main class="stack">
        <section class="months" aria-label="Months">
          <div class="group" data-tip="months"><${MonthRange} months=${shown} error=${monthsError} disabled=${busy} onPick=${pickMonth} /></div>
          <${ErrorLine} error=${monthsError} />
        </section>
        <section class=${`card padded${over ? " over" : ""}`} aria-label="Files">
          <${List} files=${screen?.files ?? []} months=${wanted} working=${working} busy=${busy} stopped=${stopped} upload=${upload} remove=${remove} />
          ${screen && html`
            <div class="ticks">
              <${Tick} id="final_2b" tip="final-2b" tick=${screen.final_2b} text="This is the final 2B, made after the IMS actions" onTick=${tick} disabled=${busy} />
              <${Tick} id="registers_are_for_client" tip="own-register" tick=${screen.registers_are_for_client} text=${`These registers are for ${about.name}`} onTick=${tick} disabled=${busy} />
            </div>`}
        </section>
        ${months.length > 0 && html`<${ClaimBy} months=${months} disabled=${busy} onChange=${changeDue} />`}
      </main>
      <div class="bar" style="flex-wrap: nowrap"><span class="soft" aria-live="polite">${filling || (working.length ? "Reading the files" : "")}</span>
        <button type="button" class="b dark" data-tip="to-review" disabled=${busy || !screen?.ready} onClick=${goOn}>Continue to review<${Icon} name="next" /></button></div>
    </div>`;
}

/**
 * Files that belong to no month here come first, as each has an error. Then a place for the 2B and
 * the GSTR-1 of each month, and one for each register. `busy` is while files are read, when more can
 * still be added.
 */
function List({ files, months, working, busy, stopped, upload, remove }) {
  const started = (kind) => files.some((file) => file.kind === kind);
  const known = months.map((one) => one.month);
  const reading = (is) => working.filter(is).map((one) => html`<${Working} key=${one.key} ...${one} />`);
  const line = (file) => {
    const now = working.find((one) => one.insteadOf === file.id);
    if (now) return html`<${Working} key=${file.id} ...${now} />`;
    const title = file.month ? monthName(file.month) : file.kind ?? file.name;
    const sub = [file.month && file.kind, title !== file.name && file.name].filter(Boolean).join(" · ");
    return html`
      <div key=${file.id} class=${`file ${file.error ? "bad" : "good"}`}><${Icon} name=${file.error ? "warning" : "tick"} />
        <div><strong>${title}</strong>${sub && html`<div class="soft small">${sub}</div>`}<${ErrorLine} error=${file.error} /></div>
        <div class="group">
          <${FileButton} label=${`Replace ${file.name}`} takes=${takes(file.kind)} disabled=${busy} onFiles=${(picked) => upload(picked, { insteadOf: file.id, kind: file.kind })}>Replace<//>
          <${Remove} label=${`Remove ${file.name}`} disabled=${busy} onClick=${() => remove(file)} />
        </div>
      </div>`;
  };
  const place = ({ key, title, sub, error, label, at }) => !stopped && html`
    <div key=${key} class=${`file ${error ? "bad" : "blank"}`}>${error && html`<${Icon} name="warning" />`}
      <div><strong>${title}</strong>${sub && html`<div class="soft small">${sub}</div>`}<${ErrorLine} error=${error} /></div>
      <${FileButton} label=${label} takes=${takes(at.kind)} disabled=${stopped} onFiles=${(picked) => upload(picked, at)}>Upload<//></div>`;
  const ofMonth = (about) => Object.entries(OF_MONTH).map(([kind, { short, missing }]) => {
    const { month } = about;
    const here = files.filter((file) => file.month === month && file.kind === kind);
    const coming = reading((one) => one.month === month && one.kind === kind);
    if (here.length || coming.length) return [...here.map(line), ...coming];
    return place({ key: `${kind} ${month}`, title: monthName(month), sub: kind, error: started(kind) && about[missing], label: `Upload the ${short} of ${monthName(month)}`, at: { kind, month } });
  });
  const ofRegister = (kind) => {
    const here = files.filter((file) => file.kind === kind);
    const name = kind.toLowerCase();
    return html`${here.map(line)}${reading((one) => one.kind === kind && !one.insteadOf)}
      ${place({ key: kind, title: here.length ? `Another ${name}` : kind, label: `Upload the ${name}`, at: { kind } })}`;
  };
  return html`
    ${files.filter((file) => !REGISTERS.includes(file.kind) && !(file.kind && known.includes(file.month))).map(line)}
    ${reading((one) => !one.insteadOf && !one.month && !REGISTERS.includes(one.kind))}
    ${months.map(ofMonth)}
    ${!months.length && Object.entries(OF_MONTH).map(([kind, { short }]) => place({ key: kind, title: kind, label: `Upload the ${short}`, at: { kind } }))}
    ${REGISTERS.map(ofRegister)}`;
}

/** What the file picker shows for a place. */
const takes = (kind) => (kind ? OF_MONTH[kind]?.takes ?? "excel" : "both");

const Working = ({ name, step }) => html`
  <div class="file" role="status"><div><strong>${name}</strong><div class="line">${step}…</div></div></div>`;

const Tick = ({ id, tip, tick, text, onTick, disabled }) => tick.shown && html`
  <label class="tick" data-tip=${tip} for=${id}><input id=${id} type="checkbox" checked=${tick.ticked} disabled=${disabled} onChange=${(event) => onTick(id, event.target.checked)} />${text}</label>`;

/** The last day to claim. The due dates open only if one was extended, or if the time is over. */
function ClaimBy({ months, disabled, onChange }) {
  const [opened, setOpened] = useState(false);
  const wrong = months.some((one) => one.error);
  const first = months.map((one) => one.last_day).filter(Boolean).sort()[0];
  useEffect(() => { if (wrong) setOpened(true); }, [wrong]); // stays open once it's corrected
  return html`
    <section aria-label="Time limit">
      <div class="bar">
        <strong>${first && !wrong ? `Claim by ${writeDate(first)}` : "Time limit"}</strong>
        ${!opened && html`<button type="button" class="b" data-tip="due-date" disabled=${disabled} onClick=${() => setOpened(true)}>Change due date</button>`}
      </div>
      ${opened && months.map(({ month, due_date: due, error }) => html`
        <div key=${month} class="due">
          <label for=${`due-${month}`}>3B due date of ${monthName(month)}</label>
          <${Cell} id=${`due-${month}`} label=${`3B due date of ${monthName(month)}`} calendar="day" start=${readMonth(month)} value=${writeDate(due)} bad=${error} placeholder="dd-mm-yyyy"
            disabled=${disabled} onSave=${(typed) => onChange(month, readDate(typed))} />
          <${ErrorLine} error=${error} />
        </div>`)}
    </section>`;
}
