// Screen 1: Clients
import { api, Problem } from "../api.js";
import { html, useEffect, useRef, useState } from "../lib.js";
import { Field, Icon, NoScreen, Search, Select, Status, Top, say, sayProblem, useLoaded } from "../parts.js";
import { places } from "../places.js";

const EMPTY = { name: "", gstin: "", filing: "Monthly" };

export function Clients() {
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState(false);
  const list = useLoaded(() => api.get("/clients"), []);
  if (list.problem) return html`<${NoScreen} problem=${list.problem} />`;
  const added = (client) => {
    setAdding(false);
    list.again();
    say(`${client.name} added`);
  };
  const wanted = search.trim().toLowerCase();
  const shown = list.value?.filter((c) => `${c.name} ${c.gstin}`.toLowerCase().includes(wanted));
  return html`
    <div class="page">
      <${Top} title="Clients" lead="Open a client to start or continue a claim.">
        <${Search} label="Search name or GSTIN" value=${search} onInput=${setSearch} />
        <button type="button" class="b dark" onClick=${() => setAdding(true)}><${Icon} name="plus" />Add client</button>
      <//>
      ${adding && html`<${AddClient} onAdded=${added} onCancel=${() => setAdding(false)} />`}
      <main class="card">
        ${shown?.length > 0 && html`<${Table} clients=${shown} />`}
        ${shown?.length === 0 && (list.value.length
          ? html`<div class="empty">No client matches your search.</div>`
          : html`<div class="empty"><strong>No clients yet</strong>Click Add client to start.</div>`)}
      </main>
    </div>`;
}

const Table = ({ clients }) => html`
  <div class="scroll"><table class="t" style="min-width: 760px">
    <thead><tr><th scope="col">Client</th><th scope="col">GSTIN</th><th scope="col">Latest claim</th><th scope="col">Status</th><th scope="col"><span class="hidden">Open</span></th></tr></thead>
    <tbody>${clients.map(({ id, name, gstin, latest_claim: claim }) => html`
      <tr key=${id}>
        <th scope="row">${name}</th><td>${gstin}</td><td>${claim?.title ?? "None"}</td>
        <td><${Status} text=${claim?.status ?? "No claim yet"} /></td>
        <td class="right"><a class="b" href=${places.client(id)} aria-label=${`Open ${name}`}>Open</a></td>
      </tr>`)}</tbody>
  </table></div>`;

function AddClient({ onAdded, onCancel }) {
  const [typed, setTyped] = useState(EMPTY);
  const [problem, setProblem] = useState(null);
  const [saving, setSaving] = useState(false);
  const first = useRef();
  useEffect(() => first.current.focus(), []);
  const add = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      onAdded(await api.post("/clients", typed));
    } catch (error) {
      if (error instanceof Problem && error.status === 422) setProblem(error);
      else sayProblem(error);
      setSaving(false);
    }
  };
  const box = (name) => ({
    id: name, value: typed[name], class: `f${problem?.of(name) ? " bad" : ""}`,
    onInput: (event) => setTyped({ ...typed, [name]: event.target.value }),
  });
  return html`
    <form class="card padded" noValidate onSubmit=${add} style="display: flex; flex-wrap: wrap; align-items: flex-start; gap: 16px">
      <${Field} id="name" label="GST name" error=${problem?.of("name")} style="flex: 1 1 260px"><input ref=${first} autocomplete="off" ...${box("name")} /><//>
      <${Field} id="gstin" label="GSTIN" error=${problem?.of("gstin")} style="flex: 1 1 220px"><input autocomplete="off" ...${box("gstin")} /><//>
      <${Field} id="filing" label="Files returns" error=${problem?.of("filing")} style="flex: 0 1 200px">
        <${Select} id="filing" bad=${problem?.of("filing")} value=${typed.filing} options=${["Monthly", "Quarterly"]} onPick=${(filing) => setTyped({ ...typed, filing })} /><//>
      <div class="group" style="padding-top: 30px">
        <button type="submit" class="b dark" disabled=${saving}>Save</button>
        <button type="button" class="b" onClick=${onCancel}>Cancel</button>
      </div>
    </form>`;
}
