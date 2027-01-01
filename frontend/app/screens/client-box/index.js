// Screen 2: Client box, with the client's claims, master, 17(5) list and items
import { api } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Icon, NoScreen, Tabs, Top, useLoaded } from "../../parts.js";
import { places } from "../../places.js";
import { Answers } from "./answers.js";
import { Claims } from "./claims.js";
import { Items } from "./items.js";
import { Master } from "./master.js";

const PARTS = { Claims, Master, "17(5) list": Answers, Items };

export function ClientBox({ client }) {
  const path = `/clients/${client}`;
  const [part, setPart] = useState("Claims");
  const about = useLoaded(() => api.get(path), []);
  const lists = {
    Claims: useLoaded(() => api.get(`${path}/claims`), []),
    Master: useLoaded(() => api.get(`${path}/master`), []),
    "17(5) list": useLoaded(() => api.get(`${path}/blocked-credit`), []),
    Items: useLoaded(() => api.get(`${path}/items`), []),
  };
  const problem = about.problem ?? Object.values(lists).find((list) => list.problem)?.problem;
  if (problem) return html`<${NoScreen} problem=${problem} />`;
  if (!about.value || Object.values(lists).some((list) => !list.value)) return html`<div class="page" />`;
  const tabs = Object.entries(lists).map(([name, { value }]) => ({
    name, tip: `tab-${name.toLowerCase()}`, count: value.length, dot: value.some((row) => row.errors?.length) && "red",
  }));
  const Part = PARTS[part];
  return html`
    <div class="page full">
      <${Top} title=${about.value.name} path=${[["Clients", places.clients()]]} here=${about.value.name}>
        <a class="b dark" data-tip="new-claim" href=${places.newClaim(client)}><${Icon} name="plus" />New claim</a>
      <//>
      <${Part} key=${part} client=${client} path=${path} list=${lists[part]}
        tabs=${html`<${Tabs} label="Parts" tabs=${tabs} picked=${part} onPick=${setPart} />`} />
    </div>`;
}
