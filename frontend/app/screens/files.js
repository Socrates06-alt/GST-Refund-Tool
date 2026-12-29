// Screen 3: New claim. The files give the claim its months
import { api } from "../api.js";
import { html, useEffect, useRef, useState } from "../lib.js";
import { DropBox, ErrorLine, FileButton, Icon, NoScreen, Remove, Top, sayProblem, useLoaded } from "../parts.js";
import { go, places } from "../places.js";
import { monthName, readDate, writeDate } from "../write.js";
import { pathOf } from "./claim.js";

const REGISTER = "Purchase register";

/** `claim` is its number, or nothing if it's new. */
export function Files({ client, claim }) {
  const loaded = useLoaded(async () => {
    const [about, screen] = await Promise.all([
      api.get(`/clients/${client}`),
      claim && api.get(`/clients/${client}/claims/${claim}/files`),
    ]);
    return { about, screen };
  }, []);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value) return html`<div class="page narrow" />`;
  return html`<${Screen} client=${client} ...${loaded.value} />`;
}

function Screen({ client, about, screen: first }) {
  const [screen, setScreen] = useState(first);
  const [working, setWorking] = useState([]); // files being read: { key, name, step, insteadOf }
  const [filling, setFilling] = useState("");
  const number = useRef(first?.claim.id);
  const turn = useRef(Promise.resolve()); // files are read one after another
  const claim = screen?.claim;
  const locked = Boolean(claim) && claim.status !== "Draft";
  const pathNow = () => `/clients/${client}/claims/${number.current}`;

  /** A claim is made with its first file, so opening this screen alone leaves nothing behind. */
  const makeClaim = async () => {
    if (number.current) return;
    number.current = (await api.post(`/clients/${client}/claims`)).id;
    history.replaceState(null, "", places.files(client, number.current));
  };
  const read = async (file, { key, insteadOf }) => {
    const tell = (step) => setWorking((now) => now.map((one) => (one.key === key ? { ...one, step: step || "Reading the file" } : one)));
    try {
      tell("Sending the file");
      await makeClaim();
      const job = await api.sendFile(`${pathNow()}/files`, file, insteadOf && { instead_of: insteadOf });
      await api.finish(pathNow(), job, tell);
      setScreen(await api.get(`${pathNow()}/files`));
    } catch (problem) {
      sayProblem(problem);
    }
    setWorking((now) => now.filter((one) => one.key !== key));
  };
  const upload = (files, insteadOf) => {
    for (const file of files) {
      const one = { key: crypto.getRandomValues(new Uint32Array(2)).join(), name: file.name, step: "Waiting", insteadOf };
      setWorking((now) => [...now, one]);
      turn.current = turn.current.then(() => read(file, one));
    }
  };
  const act = async (work) => {
    try {
      setScreen(await work());
    } catch (problem) {
      sayProblem(problem);
      setScreen(await api.get(`${pathNow()}/files`));
    }
  };
  const remove = (file) => act(() => api.remove(`${pathNow()}/files/${file.id}`));
  const changeDue = (month, due) => act(() => api.put(`${pathNow()}/due-date`, { month, due_date: due }));
  const tick = (name, ticked) => {
    const ticks = { final_2b: screen.final_2b.ticked, register_is_for_client: screen.register_is_for_client.ticked, [name]: ticked };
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

  const busy = working.length > 0 || Boolean(filling) || locked;
  const months = screen?.months ?? [];
  return html`
    <div class="page narrow">
      <${Top} title=${claim?.title ?? "New claim"} path=${pathOf(client, about)} here=${months.length ? "Files" : "New claim"} step="Files"
        lead=${locked ? "These files can't be changed, as the claim is already exported." : "Add the 2B of each month you're claiming, and the purchase register if you have it."} />
      <main class="stack">
        ${!locked && html`<${DropBox} dark=${!screen?.files.length && !working.length} disabled=${Boolean(filling)} onFiles=${(files) => upload(files)}
          title="Drop your files here" sub="2B and purchase register together. The months are read from the 2B" />`}
        ${(screen?.files.length > 0 || working.length > 0) && html`
          <section class="card padded" aria-label="Files">
            ${screen && html`<${List} screen=${screen} working=${working} busy=${busy} upload=${upload} remove=${remove} />`}
            ${working.map((one) => html`<${Working} key=${one.key} ...${one} />`)}
            ${screen && html`
              <div class="ticks">
                <${Tick} id="final_2b" tick=${screen.final_2b} text="This is the final 2B, made after the IMS actions" onTick=${tick} disabled=${busy} />
                <${Tick} id="register_is_for_client" tick=${screen.register_is_for_client} text=${`This register is for ${about.name}`} onTick=${tick} disabled=${busy} />
              </div>`}
          </section>`}
        ${months.length > 0 && html`<${ClaimBy} months=${months} disabled=${busy} onChange=${changeDue} />`}
      </main>
      <div class="bar" style="flex-wrap: nowrap"><span class="soft" aria-live="polite">${filling || (locked ? "" : whatsLeft(screen, working))}</span>
        <button type="button" class="b dark" disabled=${busy || !screen?.ready} onClick=${goOn}>Continue to review<${Icon} name="next" /></button></div>
    </div>`;
}

/** The claim's months in order, then the 2Bs that aren't of these months, then the registers. */
function List({ screen, working, busy, upload, remove }) {
  const replaced = new Set(working.map((one) => one.insteadOf));
  const files = screen.files.filter((file) => !replaced.has(file.id));
  const months = screen.months.map((one) => one.month);
  const line = (file) => {
    const title = file.month ? monthName(file.month) : file.kind ?? file.name;
    const sub = [file.month && file.kind, title !== file.name && file.name].filter(Boolean).join(" · ");
    return html`
      <div key=${file.id} class=${`file ${file.error ? "bad" : "good"}`}><${Icon} name=${file.error ? "warning" : "tick"} />
        <div><strong>${title}</strong>${sub && html`<div class="soft small">${sub}</div>`}<${ErrorLine} error=${file.error} /></div>
        <div class="group">
          ${file.error && html`<${FileButton} disabled=${busy} onFiles=${(picked) => upload(picked, file.id)}>Replace<//>`}
          <${Remove} label=${`Remove ${file.name}`} disabled=${busy} onClick=${() => remove(file)} />
        </div>
      </div>`;
  };
  return html`
    ${screen.months.map(({ month, missing }) => html`
      ${files.filter((file) => file.month === month).map(line)}
      ${missing && html`
        <div key=${month} class="file bad"><${Icon} name="warning" /><div><strong>${monthName(month)}</strong><${ErrorLine} error=${missing} /></div>
          <${FileButton} disabled=${busy} onFiles=${(picked) => upload(picked)}>Choose file<//></div>`}`)}
    ${files.filter((file) => file.kind !== REGISTER && !months.includes(file.month)).map(line)}
    ${files.filter((file) => file.kind === REGISTER).map(line)}`;
}

const Working = ({ name, step }) => html`
  <div class="file" role="status"><div><strong>${name}</strong><div class="line">${step}…</div></div></div>`;

const Tick = ({ id, tick, text, onTick, disabled }) => tick.shown && html`
  <label class="tick" for=${id}><input id=${id} type="checkbox" checked=${tick.ticked} disabled=${disabled} onChange=${(event) => onTick(id, event.target.checked)} />${text}</label>`;

/** The last day to claim. The due dates open only if one was extended, or if the time is over. */
function ClaimBy({ months, disabled, onChange }) {
  const [opened, setOpened] = useState(false);
  const wrong = months.some((one) => one.error);
  const first = months.map((one) => one.last_day).filter(Boolean).sort()[0];
  useEffect(() => { if (wrong) setOpened(true); }, [wrong]); // stays open once it's corrected
  return html`
    <section class="card padded" aria-label="Time limit">
      <div class="bar">
        <div><strong>${first && !wrong ? `Claim by ${writeDate(first)}` : "Time limit"}</strong><div class="soft small">2 years from the 3B due date</div></div>
        ${!opened && html`<button type="button" class="b" disabled=${disabled} onClick=${() => setOpened(true)}>Change due date</button>`}
      </div>
      ${opened && months.map(({ month, due_date: due, error }) => html`
        <div key=${month} class="due">
          <label for=${`due-${month}`}>3B due date of ${monthName(month)}</label>
          <input id=${`due-${month}`} key=${due} class=${`f${error ? " bad" : ""}`} inputmode="numeric" autocomplete="off" placeholder="dd-mm-yyyy"
            disabled=${disabled} defaultValue=${writeDate(due)} onChange=${(event) => onChange(month, readDate(event.target.value))} />
          <${ErrorLine} error=${error} />
        </div>`)}
    </section>`;
}

function whatsLeft(screen, working) {
  if (working.length) return "Reading the files";
  if (screen?.ready) return "Everything is ready";
  const left = [
    !screen?.months.length && "add a 2B",
    screen?.months.some((one) => one.missing) && "add the missing 2B",
    screen?.files.some((file) => file.error) && "correct the files in red",
    screen?.months.some((one) => one.error) && "correct the due date",
    screen?.final_2b.error && "tick that the 2B is final",
    screen?.register_is_for_client.error && "tick whose register it is",
  ].filter(Boolean);
  return `Left: ${left.join(", ")}`;
}
