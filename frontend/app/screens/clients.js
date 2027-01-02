// Screen 1: Clients
import { AddBox, Fields, useTyped } from "../add.js";
import { api } from "../api.js";
import { html, useState } from "../lib.js";
import { Icon, NoScreen, Pop, Remove, Search, Status, Top, say, sayProblem, useLoaded } from "../parts.js";
import { places } from "../places.js";
import { Wait } from "../stage.js";
import { AccountButton } from "./account.js";

const COLUMNS = [
  { name: "name", label: "GST name" },
  { name: "gstin", label: "GSTIN" },
];

export function Clients() {
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState(null); // { client, anchor }, while asked if it's to go
  const list = useLoaded(() => api.get("/clients"), []);
  if (list.problem) return html`<${NoScreen} problem=${list.problem} />`;
  if (!list.value) return html`<${Wait} />`;
  const added = (client) => {
    setAdding(false);
    list.again();
    say(`${client.name} added`);
  };
  const remove = async ({ id, name }) => {
    setRemoving(null);
    try {
      await api.remove(`/clients/${id}`);
      say(`${name} removed`);
    } catch (problem) {
      sayProblem(problem);
    }
    await list.again();
  };
  const ask = (client, anchor) => setRemoving((now) => (now?.anchor === anchor ? null : { client, anchor }));
  const wanted = search.trim().toLowerCase();
  const shown = list.value.filter((c) => `${c.name} ${c.gstin}`.toLowerCase().includes(wanted));
  return html`
    <div class="page">
      <${Top} title="Clients">
        <${Search} label="Search name or GSTIN" value=${search} onInput=${setSearch} />
        <button type="button" class="b dark" data-tip="add-client" onClick=${() => setAdding(true)}><${Icon} name="plus" />Add client</button>
        <${AccountButton} />
      <//>
      ${adding && html`<${AddClient} onAdded=${added} onClose=${() => setAdding(false)} />`}
      <main class="card">
        ${shown.length > 0 && html`<${Table} clients=${shown} onRemove=${ask} />`}
        ${shown.length === 0 && (list.value.length
          ? html`<div class="empty"><strong>No match</strong></div>`
          : html`<div class="empty"><strong>No clients yet</strong></div>`)}
      </main>
      ${removing && html`<${Pop} title=${removing.client.name} anchor=${removing.anchor} onClose=${() => setRemoving(null)}
        items=${[{ text: "Remove client and all data", go: () => remove(removing.client) }]} />`}
    </div>`;
}

const Table = ({ clients, onRemove }) => html`
  <div class="scroll"><table class="t" style="min-width: 760px">
    <thead><tr><th scope="col">Client</th><th scope="col">GSTIN</th><th scope="col">Latest claim</th><th scope="col">Status</th><th scope="col"><span class="hidden">Actions</span></th></tr></thead>
    <tbody>${clients.map((client) => {
      const { id, name, gstin, latest_claim: claim } = client;
      return html`
      <tr key=${id}>
        <th scope="row">${name}</th><td>${gstin}</td><td>${claim?.title ?? "None"}</td>
        <td><${Status} text=${claim?.status ?? "No claim yet"} /></td>
        <td><div class="group" style="justify-content: flex-end; flex-wrap: nowrap"><a class="b" data-tip="open-client" href=${places.client(id)} aria-label=${`Open ${name}`}>Open</a>
          <${Remove} tip="remove-client" label=${`Remove ${name}`} onClick=${({ currentTarget }) => onRemove(client, currentTarget)} /></div></td>
      </tr>`;
    })}</tbody>
  </table></div>`;

function AddClient({ onAdded, onClose }) {
  const { typed, type, now } = useTyped({});
  return html`
    <${AddBox} title="Add client" names=${COLUMNS.map((one) => one.name)} onClose=${onClose} onAdd=${async () => onAdded(await api.post("/clients", now()))}>
      ${(problem) => html`<${Fields} columns=${COLUMNS} values=${typed} problem=${problem} onType=${type} />`}<//>`;
}
