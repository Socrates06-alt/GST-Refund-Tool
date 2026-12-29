// The claims of a client, and the months claimed before using the tool
import { api, Problem } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Icon, Pop, Remove, Select, Status, say, sayProblem, useLoaded } from "../../parts.js";
import { places } from "../../places.js";
import { monthName, monthsBetween, thisMonth } from "../../write.js";

export function Claims({ client, path, list, tabs }) {
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState(null);
  /** Sends a request about a claim, then shows the claims again. */
  const send = async (work, done) => {
    try {
      await work();
      if (done) say(done);
    } catch (problem) {
      sayProblem(problem);
    }
    setRemoving(null);
    await list.again();
  };
  const actions = { client, path: `${path}/claims`, send, setRemoving, again: list.again };
  const claims = list.value;
  const next = useLoaded(() => api.get(`${path}/claims/next`), [claims]).value?.month;
  return html`
    <div class="bar">${tabs}<div class="group" style="gap: 8px 16px">${next && html`<span class="soft">Next to claim: ${monthName(next)}</span>`}
      <button type="button" class="b" disabled=${adding} onClick=${() => setAdding(true)}><${Icon} name="plus" />Add earlier claim</button></div></div>
    <main class="card long"><div class="scroll"><table class="t" style="min-width: 760px">
      <thead><tr><th scope="col">Months</th><th scope="col">Status</th><th scope="col"><span class="hidden">Actions</span></th></tr></thead>
      <tbody>
        ${adding && html`<${EarlierClaim} key="new" ...${actions} onDone=${() => setAdding(false)} />`}
        ${claims.map((claim) => (claim.is_earlier
          ? html`<${EarlierClaim} key=${claim.id} claim=${claim} ...${actions} />`
          : html`<${OneClaim} key=${claim.id} claim=${claim} ...${actions} />`))}
      </tbody>
    </table></div>
    ${!claims.length && !adding && html`<div class="empty"><strong>No claims yet</strong>Click New claim to start.</div>`}</main>
    <div class="soft">Add the months claimed before using this tool, so the same month is never claimed twice.</div>
    ${removing && html`<${Pop} title=${removing.claim.title} anchor=${removing.anchor} onClose=${() => setRemoving(null)}
      items=${[{ text: "Remove this draft", sub: "Its files and changes go too", go: removing.go }]} />`}`;
}

function OneClaim({ claim, client, path, send, setRemoving }) {
  const move = (to, done) => send(() => api.post(`${path}/${claim.id}/${to}`, { seen: claim.version }), done);
  const remove = () => send(() => api.remove(`${path}/${claim.id}`, claim.version), "Draft removed");
  const button = (text, go) => html`<button type="button" class="b" onClick=${go}>${text}</button>`;
  const open = (text) => html`<a class="b" href=${places.claim(client, claim)} aria-label=${`${text} ${claim.title}`}>${text}</a>`;
  return html`
    <tr>
      <th scope="row">${claim.title}</th>
      <td><${Status} text=${claim.status} /></td>
      <td><div class="group" style="justify-content: flex-end; flex-wrap: nowrap">
        ${claim.status === "Draft" && html`${open("Continue")}<${Remove} label=${`Remove ${claim.title}`}
          onClick=${(event) => setRemoving({ claim, go: remove, anchor: event.currentTarget })} />`}
        ${claim.status === "Exported" && html`${open("Open")}${button("Correct it", () => move("open-again", "Opened again as a draft"))}${button("Mark as filed", () => move("filed", "Marked as filed"))}`}
        ${claim.status === "Filed" && html`${open("Open")}${button("Undo filed", () => move("not-filed", "Marked as exported"))}`}
      </div></td>
    </tr>`;
}

/** Every month since GST began, the newest first. */
const MONTHS = monthsBetween("072017", thisMonth()).reverse().map((month) => ({ value: month, text: monthName(month) }));

/** Saved as soon as both months are right. Until then its error is shown. */
function EarlierClaim({ claim, path, send, again, onDone }) {
  const [months, setMonths] = useState({ first: claim?.first, last: claim?.last });
  const [error, setError] = useState(null);
  const change = async (name, month) => {
    const next = { ...months, [name]: month };
    setMonths(next);
    try {
      if (claim) await api.put(`${path}/earlier/${claim.id}`, { ...next, seen: claim.version });
      else await api.post(`${path}/earlier`, next);
      setError(null);
      say("Earlier claim saved");
      onDone?.();
      await again();
    } catch (problem) {
      if (problem instanceof Problem && problem.status === 422) setError(problem.errors[0]);
      else sayProblem(problem);
    }
  };
  const remove = () => (claim ? send(() => api.remove(`${path}/${claim.id}`, claim.version), "Earlier claim removed") : onDone());
  const box = (name, label) => html`<${Select} label=${label} bad=${error} shown width="170px" options=${MONTHS} value=${months[name]} onPick=${(month) => change(name, month)} />`;
  return html`
    <tr>
      <td><div class="group" style="padding-left: 0">${box("first", "From month")}<span>to</span>${box("last", "To month")}</div></td>
      <td class="status">${claim || error ? html`<${Status} error=${error} text="Claimed earlier" />` : html`<span class="line">Pick both months</span>`}</td>
      <td class="right"><${Remove} label="Remove this claim" onClick=${remove} /></td>
    </tr>`;
}
