// Screen 4: Upload
import { api } from "../api.js";
import { html, useState } from "../lib.js";
import { Remove, ErrorLine, FileButton, Icon, NoScreen, Top, sayProblem } from "../parts.js";
import { go, places } from "../places.js";
import { monthName, monthsBetween } from "../write.js";
import { pathOf, useClaim } from "./claim.js";

const TWO_B = "GSTR-2B", REGISTER = "Purchase register";

export function Upload({ client, claim }) {
  const loaded = useClaim(client, claim, async (path) => ({ screen: await api.get(`${path}/files`) }));
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value) return html`<div class="page narrow" />`;
  return html`<${Files} client=${client} path=${loaded.path} ...${loaded.value} />`;
}

function Files({ client, path, about, claim, screen: first }) {
  const [screen, setScreen] = useState(first);
  const [working, setWorking] = useState([]); // files being read: { key, kind, name, step, month, insteadOf }
  const [filling, setFilling] = useState("");
  const locked = claim.status !== "Draft";

  /** Reads the files one after another, and shows each as soon as it's read. */
  const upload = async (kind, files, { month, insteadOf } = {}) => {
    const waiting = files.map((file, n) => ({ key: `${Date.now()}-${n}`, kind, name: file.name, step: "Waiting", month, insteadOf }));
    setWorking((now) => [...now, ...waiting]);
    for (const [n, file] of files.entries()) {
      const { key } = waiting[n];
      const tell = (step) => setWorking((now) => now.map((one) => (one.key === key ? { ...one, step: step || "Reading the file" } : one)));
      try {
        tell("Sending the file");
        const job = await api.sendFile(`${path}/files`, file, { kind, ...(insteadOf && { instead_of: insteadOf }) });
        await api.finish(path, job, tell);
        setScreen(await api.get(`${path}/files`));
      } catch (problem) {
        sayProblem(problem);
      }
      setWorking((now) => now.filter((one) => one.key !== key));
    }
  };
  const act = async (work) => {
    try {
      setScreen(await work());
    } catch (problem) {
      sayProblem(problem);
      setScreen(await api.get(`${path}/files`));
    }
  };
  const remove = (file) => act(() => api.remove(`${path}/files/${file.id}`));
  const tick = (name, ticked) => {
    const ticks = { final_2b: screen.final_2b.ticked, register_is_for_client: screen.register_is_for_client.ticked, [name]: ticked };
    setScreen({ ...screen, [name]: { ...screen[name], ticked } });
    return act(() => api.put(`${path}/ticks`, ticks));
  };
  const goOn = async () => {
    if (!screen.claim.needs_filling) return go(places.review(client, claim.id));
    setFilling("Filling 1A");
    try {
      await api.finish(path, await api.post(`${path}/fill`), (step) => step && setFilling(step));
      go(places.review(client, claim.id));
    } catch (problem) {
      sayProblem(problem);
      setFilling("");
    }
    return undefined;
  };

  const busy = working.length > 0 || Boolean(filling) || locked;
  const of = (kind) => screen.files.filter((file) => file.kind === kind);
  const about2b = { screen, working: working.filter((one) => one.kind === TWO_B), busy, upload, remove };
  return html`
    <div class="page narrow">
      <${Top} title="Upload files" path=${pathOf(client, about)} here=${`${claim.title} / Upload`} step="Upload"
        lead="Add the 2B, and the purchase register if you have it." />
      <main class="stack">
        <section class="card padded">
          <div class="bar" style="margin-bottom: 16px"><h2>GSTR-2B</h2>
            <${FileButton} many disabled=${busy} onFiles=${(files) => upload(TWO_B, files)}>Add 2B<//></div>
          <${TwoBs} ...${about2b} claim=${claim} files=${of(TWO_B)} />
          <${Tick} id="final_2b" tick=${screen.final_2b} text="This is the final 2B, made after the IMS actions" onTick=${tick} disabled=${busy} />
        </section>
        <section class="card padded">
          <div class="bar" style="margin-bottom: 16px">
            <div><h2>Purchase register</h2><div class="soft small">Optional. Add nearby months too, if you have them</div></div>
            <${FileButton} many disabled=${busy} onFiles=${(files) => upload(REGISTER, files)}>Add register<//>
          </div>
          ${of(REGISTER).map((file) => html`
            <div key=${file.id} class=${`file${file.error ? " bad" : " good"}`}><${Icon} name=${file.error ? "warning" : "tick"} /><div><strong>${file.name}</strong><${ErrorLine} error=${file.error} /></div>
              <${Remove} label=${`Remove ${file.name}`} disabled=${busy} onClick=${() => remove(file)} /></div>`)}
          ${working.filter((one) => one.kind === REGISTER).map((one) => html`<${Working} key=${one.key} title=${one.name} step=${one.step} />`)}
          <${Tick} id="register_is_for_client" tick=${screen.register_is_for_client} text=${`This register is for ${about.name}`} onTick=${tick} disabled=${busy} />
        </section>
      </main>
      <div class="bar"><span class="soft" aria-live="polite">${filling || whatsLeft(screen, working)}</span>
        <button type="button" class="b dark" disabled=${busy || !screen.ready} onClick=${goOn}>Continue to review<${Icon} name="next" /></button></div>
    </div>`;
}

/** One line for each month of the claim, and one for any file that isn't of these months. */
function TwoBs({ claim, screen, files, working, busy, upload, remove }) {
  const months = monthsBetween(claim.first, claim.last);
  const replaced = new Set(working.map((one) => one.insteadOf));
  const line = (file) => replaced.has(file.id) ? null : html`
    <div key=${file.id} class=${`file ${file.error ? "bad" : "good"}`}><${Icon} name=${file.error ? "warning" : "tick"} />
      <div><strong>${file.month ? monthName(file.month) : "Month not known"}</strong><div class="soft small">${file.name}</div><${ErrorLine} error=${file.error} /></div>
      <div class="group">
        ${file.error && html`<${FileButton} disabled=${busy} onFiles=${(picked) => upload(TWO_B, picked, { month: file.month, insteadOf: file.id })}>Replace<//>`}
        <${Remove} label=${`Remove ${file.name}`} disabled=${busy} onClick=${() => remove(file)} />
      </div>
    </div>`;
  const missing = Object.fromEntries(screen.missing.map(({ month, error }) => [month, error]));
  const waits = (month) => working.some((one) => one.month === month && !one.insteadOf);
  return html`
    ${months.map((month) => html`
      ${files.filter((file) => file.month === month).map(line)}
      ${missing[month] && !waits(month) && html`
        <div key=${month} class="file bad"><${Icon} name="warning" /><div><strong>${monthName(month)}</strong><div class="soft small">No file yet</div><${ErrorLine} error=${missing[month]} /></div>
          <${FileButton} disabled=${busy} onFiles=${(picked) => upload(TWO_B, picked, { month })}>Choose file<//></div>`}`)}
    ${files.filter((file) => !months.includes(file.month)).map(line)}
    ${working.map((one) => html`<${Working} key=${one.key} title=${one.month ? monthName(one.month) : one.name} name=${one.month && one.name} step=${one.step} />`)}`;
}

const Working = ({ title, name, step }) => html`
  <div class="file" role="status"><div><strong>${title}</strong>${name && html`<div class="soft small">${name}</div>`}<div class="line">${step}…</div></div></div>`;

const Tick = ({ id, tick, text, onTick, disabled }) => tick.shown && html`
  <label class="tick" for=${id}><input id=${id} type="checkbox" checked=${tick.ticked} disabled=${disabled} onChange=${(event) => onTick(id, event.target.checked)} />${text}</label>`;

function whatsLeft(screen, working) {
  if (working.length) return "Reading the files";
  if (screen.ready) return "Everything is ready";
  const left = [
    screen.missing.length && "upload the 2B",
    screen.files.some((file) => file.error) && "correct the files in red",
    screen.final_2b.error && "tick that the 2B is final",
    screen.register_is_for_client.error && "tick whose register it is",
  ].filter(Boolean);
  return `Left: ${left.join(", ")}`;
}
