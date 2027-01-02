// Screen 2: Client box, with the client's claims, master and 17(5) list
import { api } from "../../api.js";
import { html, useState } from "../../lib.js";
import { Icon, NoScreen, Tabs, Top, useLoaded } from "../../parts.js";
import { places } from "../../places.js";
import { Wait } from "../../stage.js";
import { Answers } from "./answers.js";
import { Claims } from "./claims.js";
import { Items } from "./items.js";
import { Master } from "./master.js";

// What each tab opens. The master has two lists, one for each side of 1A
const PARTS = { Claims: { Claims }, Master: { Inward: Master, Outward: Items }, "17(5) list": { "17(5) list": Answers } };

export function ClientBox({ client }) {
  const path = `/clients/${client}`;
  const [part, setPart] = useState("Claims");
  const [side, setSide] = useState("Inward");
  const about = useLoaded(() => api.get(path), []);
  const lists = {
    Claims: useLoaded(() => api.get(`${path}/claims`), []),
    Inward: useLoaded(() => api.get(`${path}/master`), []),
    "17(5) list": useLoaded(() => api.get(`${path}/blocked-credit`), []),
    Outward: useLoaded(() => api.get(`${path}/items`), []),
  };
  const problem = about.problem ?? Object.values(lists).find((list) => list.problem)?.problem;
  if (problem) return html`<${NoScreen} problem=${problem} />`;
  if (!about.value || Object.values(lists).some((list) => !list.value)) return html`<${Wait} />`;
  const tabOf = (name, names) => {
    const rows = names.flatMap((one) => lists[one].value);
    return { name, count: rows.length, dot: rows.some((row) => row.errors?.length) && "red" };
  };
  const tabs = Object.entries(PARTS).map(([name, its]) => ({ ...tabOf(name, Object.keys(its)), tip: `tab-${name.toLowerCase()}` }));
  const inside = Object.keys(PARTS[part]);
  const shown = inside.length > 1 ? side : inside[0];
  const Part = PARTS[part][shown];
  return html`
    <div class="page full">
      <${Top} title=${about.value.name} path=${[["Clients", places.clients()]]} here=${about.value.name}>
        <a class="b dark" data-tip="new-claim" href=${places.newClaim(client)}><${Icon} name="plus" />New claim</a>
      <//>
      <${Part} key=${shown} client=${client} path=${path} list=${lists[shown]}
        tabs=${html`<div class="group"><${Tabs} label="Parts" tabs=${tabs} picked=${part} onPick=${setPart} />
          ${inside.length > 1 && html`<${Tabs} label="Side" tip="master-side" tabs=${inside.map((name) => tabOf(name, [name]))} picked=${side} onPick=${setSide} />`}</div>`} />
    </div>`;
}
