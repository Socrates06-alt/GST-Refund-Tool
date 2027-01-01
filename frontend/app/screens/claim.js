// What Review and Export need of a claim. They open at any time, and say so if there's nothing in them yet
import { api } from "../api.js";
import { html, useState } from "../lib.js";
import { NoScreen, Top, useLoaded } from "../parts.js";
import { places } from "../places.js";

export const pathOf = (client, about) => [["Clients", places.clients()], [about.name, places.client(client)]];

/**
 * Loads the client and the claim, and fills 1A first if its files are right but changed since.
 * `children` draws the screen from them. `claim` is the claim's number, or nothing if it's new.
 */
export function Opened({ client, claim: id, step, children }) {
  const [filling, setFilling] = useState("");
  const path = `/clients/${client}/claims/${id}`;
  const loaded = useLoaded(async () => {
    const about = await api.get(`/clients/${client}`);
    if (!id) return { about };
    const find = async () => {
      const claims = await api.get(`/clients/${client}/claims`);
      return claims.find((one) => String(one.id) === id) ?? await api.get(`${path}/files`); // gives "Not found"
    };
    const claim = await find();
    if (claim.status !== "Draft" || !claim.needs_filling) return { about, claim };
    const screen = await api.get(`${path}/files`);
    if (!screen.ready) return { about, claim, started: screen.files.length > 0 };
    setFilling("Filling 1A");
    await api.finish(path, await api.post(`${path}/fill`), (now) => now && setFilling(now));
    return { about, claim: await find() };
  }, []);
  if (loaded.problem) return html`<${NoScreen} problem=${loaded.problem} />`;
  if (!loaded.value) return html`<div class="page narrow">${filling && html`<main class="card empty" aria-live="polite">${filling}…</main>`}</div>`;
  const { about, claim, started } = loaded.value;
  const closed = step === "Review" && claim && claim.status !== "Draft";
  if (claim && !claim.needs_filling && !closed) return children({ about, claim, path });
  const files = places.steps(client, id).Files;
  const month = claim?.first ? ` ${claim.title}` : "";
  const [name, line, button, place] = closed
    ? [`Already ${claim.status.toLowerCase()}`, "Open the claim again to change its rows", "Go to claims", places.client(client)]
    : [`Nothing to ${step.toLowerCase()} yet`, started ? "Finish the files first" : "Upload the files first", "Go to files", files];
  return html`
    <div class="page narrow">
      <${Top} title=${`${step}${month}`} path=${[...pathOf(client, about), [claim?.title ?? "New claim", files]]} here=${step} step=${step}
        links=${places.steps(client, id)} unfinished=${closed ? [] : ["Files", "Review"]} />
      <main class="card empty"><strong>${name}</strong>${line}<div style="margin-top: 24px"><a class="b dark" href=${place}>${button}</a></div></main>
    </div>`;
}
