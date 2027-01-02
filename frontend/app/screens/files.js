// Screen 3: New claim. Its months, and a place to upload each file
import { api, Problem } from "../api.js";
import { html, useRef, useState } from "../lib.js";
import { Cell, FileButton, Icon, MonthBox, NoScreen, Remove, Status, Top, say, sayProblem, useDropped, useFilePicker, useLoaded } from "../parts.js";
import { go, places } from "../places.js";
import { monthName, monthsBetween, readDate, readMonth, writeDate } from "../write.js";
import { pathOf } from "./claim.js";
import { Wait } from "../stage.js";
import { compared, With3b } from "./with-3b.js";

const TWO_B = "GSTR-2B";
const GSTR_1 = "GSTR-1";
const GSTR_3B = "GSTR-3B";
const REGISTERS = ["Purchase register", "Sales register"];
// The files of a month: the short name, what its place takes, and where the screen says it's missing. A 3B isn't needed
const OF_MONTH = {
  [TWO_B]: { short: "2B", takes: "excel", missing: "missing" },
  [GSTR_1]: { short: "GSTR-1", takes: "portal", missing: "gstr_1_missing" },
  [GSTR_3B]: { short: "3B", takes: "pdf", optional: true },
};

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
  if (!loaded.value) return html`<${Wait} />`;
  return html`<${Screen} client=${client} ...${loaded.value} />`;
}

function Screen({ client, about, next, screen: first }) {
  const [screen, setScreen] = useState(first);
  const [picked, setPicked] = useState({ first: next, last: next }); // shown until the claim has months
  const [monthsError, setMonthsError] = useState(null);
  const [working, setWorking] = useState([]); // files being read: { key, name, step, insteadOf, month, kind }
  const number = useRef(first?.claim.id);
  const hasMonths = useRef(Boolean(first?.months.length));
  const latest = useRef(0);
  const turn = useRef(Promise.resolve()); // files are read one after another
  const refused = useRef([]); // why some of them weren't added, said together
  const claim = screen?.claim;
  const locked = Boolean(claim) && claim.status !== "Draft";
  const pathNow = () => `/clients/${client}/claims/${number.current}`;

  /** A claim is made with its first file or its months, so opening this screen alone leaves nothing behind. */
  const makeClaim = async (months) => {
    number.current = (await api.post(`/clients/${client}/claims`, months)).id;
    const now = places.steps(client, number.current);
    const [step] = Object.entries(places.steps(client)).find(([, place]) => place === location.hash) ?? [];
    if (step === "Files") history.replaceState(null, "", now.Files);
    else if (step) go(now[step]); // the client went on to another step meanwhile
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
      if (month && !insteadOf && !hasMonths.current) await saveMonths(picked); // its place was of a month only suggested so far
      else if (!number.current) await makeClaim();
      const job = await api.sendFile(`${pathNow()}/files`, file, { ...(insteadOf && { instead_of: insteadOf }), ...(kind && { place: kind }), ...(kind && month && { place_month: month }) });
      await api.finish(pathNow(), job, tell);
      const now = await api.get(`${pathNow()}/files`);
      hasMonths.current = now.months.length > 0;
      setScreen(now);
      setMonthsError(null);
    } catch (problem) {
      if (problem instanceof Problem) {
        refused.current.push(problem.text);
        say(refused.current.join(". "));
      } else sayProblem(problem);
    }
    setWorking((now) => now.filter((one) => one.key !== key));
  };
  /** `place` says where it was uploaded: the kind of file and the month its place is for, or { insteadOf }. */
  const upload = (files, place = {}) => {
    refused.current = [];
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

  const over = useDropped(upload, locked);
  const busy = locked || working.length > 0;
  const months = screen?.months ?? [];
  const own = months.length ? { first: claim.first, last: claim.last } : picked;
  const shown = monthsError?.months ?? own;
  const wanted = months.length || !own.first ? months : monthsBetween(own.first, own.last).map((month) => ({ month }));
  const with3b = compared(screen?.with_3b ?? []);
  const asked = screen && (screen.final_2b.shown || screen.registers_are_for_client.shown);
  return html`
    <div class="page narrow files-page">
      <${Top} title=${claim?.title ?? "New claim"} path=${pathOf(client, about)} here=${months.length ? "Files" : "New claim"} step="Files" links=${places.steps(client, number.current)}>
        ${!locked && html`<${FileButton} tip="upload-files" takes="all" many onFiles=${(files) => upload(files)}>Upload files<//>`}
      <//>
      <main class="stack">
        <section class=${`files${over ? " over" : ""}`} aria-label="Files">
          <${ClaimMonths} picked=${shown} months=${months} error=${monthsError} disabled=${busy} onPick=${pickMonth} onChange=${changeDue} />
          <hr />
          <${List} files=${screen?.files ?? []} months=${wanted} working=${working} busy=${busy} stopped=${locked} upload=${upload} remove=${remove} />
          ${with3b.length > 0 && html`<hr /><strong>3B check</strong><div class="slot one"><${With3b} months=${with3b} /></div>`}
          ${asked && html`<hr /><strong>Confirm</strong><div class="ticks">
            <${Tick} id="final_2b" tip="final-2b" tick=${screen.final_2b} text="This is the final 2B, made after the IMS actions" onTick=${tick} disabled=${busy} />
            <${Tick} id="registers_are_for_client" tip="own-register" tick=${screen.registers_are_for_client} text=${`These registers are for ${about.name}`} onTick=${tick} disabled=${busy} /></div>`}
        </section>
      </main>
      <div class="bar" style="flex-wrap: nowrap"><span class="soft" aria-live="polite">${working.length ? "Reading the files" : ""}</span>
        <button type="button" class="b dark" data-tip="to-review" disabled=${busy || !screen?.ready} onClick=${() => go(places.review(client, number.current))}>Continue to review<${Icon} name="next" /></button></div>
    </div>`;
}

/**
 * A line for each month, with a place for its 2B, GSTR-1 and 3B, and one for each register. What's
 * wrong with a file is shown in the place it was uploaded. A month that isn't in the claim has a
 * line only while it has a file. `busy` is while files are read, when more can still be added.
 */
function List({ files, months, working, busy, stopped, upload, remove }) {
  const started = (kind) => files.some((file) => file.kind === kind);
  const known = months.map((one) => one.month);
  const reading = (is) => working.filter((one) => !one.insteadOf && is(one)).map((one) => html`<${Working} key=${one.key} ...${one} />`);
  const chip = (file) => {
    const now = working.find((one) => one.insteadOf === file.id);
    const replace = (picked) => upload(picked, { insteadOf: file.id, kind: file.place, month: file.place_month });
    return html`<div key=${file.id}>${now ? html`<${Working} ...${now} />` : html`<${Uploaded} file=${file} busy=${busy} onReplace=${replace} onRemove=${() => remove(file)} />`}</div>`;
  };
  // A missing one only says so, as its line already has the month
  const place = ({ key, text = "Upload", error, label, at }) => !stopped && html`
    <div key=${key}><${FileButton} kind=${`file ${error ? "bad" : "blank"}`} label=${label} takes=${takes(at.kind)} onFiles=${(picked) => upload(picked, at)}>${error ? error.name : text}<//></div>`;
  const kinds = Object.entries(OF_MONTH);
  const filesOf = (kind, month) => files.filter((file) => (file.place ?? TWO_B) === kind && file.place_month === month);
  const ofMonth = (about) => html`
    <strong key=${about.month}>${monthName(about.month)}</strong>
    ${kinds.map(([kind, { short, missing }]) => {
      const { month } = about;
      const here = filesOf(kind, month);
      const coming = reading((one) => one.month === month && one.kind === kind);
      const empty = !here.length && !coming.length && known.includes(month);
      return html`<div key=${`${kind} ${month}`} class="slot" data-kind=${kind}>${here.map(chip)}${coming}
        ${empty && place({ error: started(kind) && about[missing], label: `Upload the ${short} of ${monthName(month)}`, at: { kind, month } })}</div>`;
    })}`;
  const ofAnyMonth = () => html`
    <strong>Any month</strong>
    ${kinds.map(([kind, { short }]) => {
      const here = [...filesOf(kind, null).map(chip), ...reading((one) => !one.month && one.kind === kind)];
      return html`<div key=${kind} class="slot" data-kind=${kind}>${here.length ? here : !known.length && place({ key: kind, label: `Upload the ${short}`, at: { kind } })}</div>`;
    })}`;
  const ofRegister = (kind) => {
    const here = files.filter((file) => file.place === kind);
    return html`
      <strong key=${kind}>${kind}</strong>
      <div class="slots">${here.map(chip)}${reading((one) => one.kind === kind)}
        ${place({ key: kind, text: here.length ? "Add another" : "Upload", label: `Upload the ${kind.toLowerCase()}`, at: { kind } })}</div>`;
  };
  const others = [...new Set(files.map((file) => file.place_month))].filter((month) => month && !known.includes(month)).map((month) => ({ month }));
  const lines = [...months, ...others].sort((one, other) => readMonth(one.month).localeCompare(readMonth(other.month)));
  const coming = reading((one) => !one.kind);
  return html`
      ${coming.length > 0 && html`<strong>Reading</strong><div class="slots">${coming}</div>`}
      <span class="first" />${kinds.map(([kind, { optional }]) => html`<span class="head">${kind}${optional && " (optional)"}</span>`)}
      ${(!known.length || kinds.some(([kind]) => filesOf(kind, null).length)) && ofAnyMonth()}
      ${lines.map(ofMonth)}
      <hr />
      ${REGISTERS.map(ofRegister)}`;
}

/** A file in its place: its name, or what's wrong with it, which opens the rest. */
function Uploaded({ file, busy, onReplace, onRemove }) {
  const { input, open } = useFilePicker({ takes: takes(file.place), onFiles: onReplace });
  const picks = busy ? [] : [{ text: "Replace", go: open }, { text: "Remove", go: onRemove }];
  if (file.error) return html`${input}<${Status} errors=${[file.error]} file=${file.name} picks=${picks} />`;
  return html`
    <div class="file good"><${Icon} name="tick" /><span title=${file.name}>${file.name}</span>
      <${FileButton} kind="x" icon="recheck" label=${`Replace ${file.name}`} takes=${takes(file.place)} disabled=${busy} onFiles=${onReplace} />
      <${Remove} label=${`Remove ${file.name}`} disabled=${busy} onClick=${onRemove} />
    </div>`;
}

/** What the file picker shows for a place. */
const takes = (kind) => (kind ? OF_MONTH[kind]?.takes ?? "excel" : "all");

const Working = ({ name, step }) => html`
  <div class="file" role="status"><span class="ring-turning" aria-hidden="true" /><span title=${name}>${step}…</span></div>`;

const Tick = ({ id, tip, tick, text, onTick, disabled }) => tick.shown && html`
  <label class="tick" data-tip=${tip} for=${id}><input id=${id} type="checkbox" checked=${tick.ticked} disabled=${disabled} onChange=${(event) => onTick(id, event.target.checked)} />${text}</label>`;

/**
 * From, To and the last day to claim. A 3B due date is shown only if the time is over, as it may
 * have been extended, or if it was changed before.
 */
function ClaimMonths({ picked, months, error, disabled, onPick, onChange }) {
  const first = months.map((one) => one.last_day).filter(Boolean).sort()[0];
  const dues = months.filter((one) => one.error || one.due_changed);
  const box = (name, label, other) => html`<div class="slot" data-kind=${label.split(" ")[0]}><${MonthBox} label=${label} bad=${error} disabled=${disabled} value=${picked[name]} start=${picked[other]} onPick=${(month) => onPick(name, month)} /></div>`;
  return html`
    <span class="first" /><span class="head">From</span><span class="head">To</span><span class="head">${first && !error && "Claim by"}</span>
    <strong>Months</strong>
    <div class="pair" data-tip="months">${box("first", "From month", "last")}${box("last", "To month", "first")}</div>
    ${error ? html`<div><${Status} errors=${[error]} /></div>` : first ? html`<div class="slot" data-kind="Claim by"><span class="plain">${writeDate(first)}</span></div>` : html`<span class="first" />`}
    ${dues.length > 0 && html`<span class="first" /><span class="head due">3B due date</span>`}
    ${dues.map(({ month, due_date: due, error: wrong }) => html`
      <strong key=${month}>${monthName(month)}</strong>
      <div class="slot one" data-kind="3B due date" data-tip="due-date"><${Cell} id=${`due-${month}`} label=${`3B due date of ${monthName(month)}`} calendar="day" start=${readMonth(month)} value=${writeDate(due)} bad=${wrong} placeholder="dd-mm-yyyy"
        disabled=${disabled} onSave=${(typed) => onChange(month, readDate(typed))} /></div>
      ${wrong && html`<div class="beside"><${Status} errors=${[wrong]} /></div>`}`)}`;
}
