// What every screen of a claim needs: whose it is, and which months
import { api } from "../api.js";
import { useLoaded } from "../parts.js";
import { places } from "../places.js";

/** Loads the client and the claim, with whatever else the screen needs. */
export function useClaim(client, id, more = async () => ({})) {
  const path = `/clients/${client}/claims/${id}`;
  const loaded = useLoaded(async () => {
    const [about, claims] = await Promise.all([api.get(`/clients/${client}`), api.get(`/clients/${client}/claims`)]);
    const claim = claims.find((one) => String(one.id) === id) ?? await api.get(`${path}/files`); // gives "Not found"
    return { about, claim, ...await more(path, claim) };
  }, []);
  return { ...loaded, path };
}

export const pathOf = (client, about) => [["Clients", places.clients()], [about.name, places.client(client)]];
