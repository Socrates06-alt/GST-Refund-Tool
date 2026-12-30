// The claims of a client, and the months claimed before using the tool
import { AddBox, useTyped } from "../../add.js";
import { api, Problem } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Icon, MonthRange, Pop, Remove, Status, say, sayProblem } from "../../parts.js";
import { places } from "../../places.js";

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
  const added = async () => { setAdding(false); say("Earlier claim added"); await list.again(); };
  return html`
    <div class="bar">${tabs}
      <button type="button" class="b" data-tip="earlier-claim" onClick=${() => setAdding(true)}><${Icon} name="plus" />Add earlier claim</button></div>
    <main class="card long"><div class="scroll"><table class="t" style="min-width: 760px">
      <thead><tr><th scope="col">Months</th><th scope="col">Status</th><th scope="col"><span class="hidden">Actions</span></th></tr></thead>
      <tbody>
        ${claims.map((claim) => (claim.is_earlier
          ? html`<${EarlierClaim} key=${claim.id} claim=${claim} ...${actions} />`
          : html`<${OneClaim} key=${claim.id} claim=${claim} ...${actions} />`))}
      </tbody>
    </table></div>
    ${!claims.length && html`<div class="empty"><strong>No claims yet</strong></div>`}</main>
    ${removing && html`<${Pop} title=${removing.claim.title} anchor=${removing.anchor} onClose=${() => setRemoving(null)}
      items=${[{ text: "Remove this draft and its files", go: removing.go }]} />`}
    ${adding && html`<${AddEarlier} path=${`${path}/claims/earlier`} onAdded=${added} onClose=${() => setAdding(false)} />`}`;
}

function AddEarlier({ path, onAdded, onClose }) {
  const { typed, type, now } = useTyped({});
  const add = async () => { await api.post(path, now()); await onAdded(); };
  return html`
    <${AddBox} title="Add earlier claim" onClose=${onClose} onAdd=${add}>
      ${(problem) => html`<div class="group"><${MonthRange} months=${typed} error=${problem} onPick=${type} /></div>`}<//>`;
}

function OneClaim({ claim, client, path, send, setRemoving }) {
  const move = (to, done) => send(() => api.post(`${path}/${claim.id}/${to}`, { seen: claim.version }), done);
  const remove = () => send(() => api.remove(`${path}/${claim.id}`, claim.version), "Draft removed");
  const button = (text, go, tip) => html`<button type="button" class="b" data-tip=${tip} onClick=${go}>${text}</button>`;
  const open = (text) => html`<a class="b" href=${places.claim(client, claim)} aria-label=${`${text} ${claim.title}`}>${text}</a>`;
  return html`
    <tr>
      <th scope="row">${claim.title}</th>
      <td><${Status} text=${claim.status} /></td>
      <td><div class="group" style="justify-content: flex-end; flex-wrap: nowrap">
        ${claim.status === "Draft" && html`${open("Continue")}<${Remove} label=${`Remove ${claim.title}`}
          onClick=${({ currentTarget: anchor }) => setRemoving((now) => (now?.anchor === anchor ? null : { claim, go: remove, anchor }))} />`}
        ${claim.status === "Exported" && html`${open("Open")}${button("Correct it", () => move("open-again", "Opened again as a draft"), "correct-claim")}${button("Mark as filed", () => move("filed", "Marked as filed"), "file-claim")}`}
        ${claim.status === "Filed" && html`${open("Open")}${button("Undo filed", () => move("not-filed", "Marked as exported"))}`}
      </div></td>
    </tr>`;
}

/** Saved as soon as both months are right. Until then its error is shown. */
function EarlierClaim({ claim, path, send, again }) {
  const [months, setMonths] = useState({ first: claim.first, last: claim.last });
  const [error, setError] = useState(null);
  const change = async (name, month) => {
    const next = { ...months, [name]: month };
    setMonths(next);
    try {
      await api.put(`${path}/earlier/${claim.id}`, { ...next, seen: claim.version });
      setError(null);
      say("Earlier claim saved");
      await again();
    } catch (problem) {
      if (problem instanceof Problem && problem.status === 422) setError(problem.errors[0]);
      else sayProblem(problem);
    }
  };
  const remove = () => send(() => api.remove(`${path}/${claim.id}`, claim.version), "Earlier claim removed");
  return html`
    <tr>
      <td><div class="group" style="padding-left: 0"><${MonthRange} months=${months} error=${error} onPick=${change} /></div></td>
      <td class="status"><${Status} errors=${error ? [error] : []} text="Claimed earlier" /></td>
      <td class="right"><${Remove} label="Remove this claim" onClick=${remove} /></td>
    </tr>`;
}
