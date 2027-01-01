// The address of each screen, such as #/clients/3/claims/5/review
import { useEffect, useState } from "./lib.js";

export const places = {
  clients: () => "#/clients",
  client: (client) => `#/clients/${client}`,
  newClaim: (client) => `#/clients/${client}/new-claim`,
  files: (client, claim) => `#/clients/${client}/claims/${claim}/files`,
  review: (client, claim, side = "inward") => `#/clients/${client}/claims/${claim}/review${side === "inward" ? "" : `/${side}`}`,
  toCorrect: (client, claim, side) => `#/clients/${client}/claims/${claim}/review/${side}/errors`,
  withHsn: (client, claim, hsn) => `#/clients/${client}/claims/${claim}/review/outward/${hsn}`,
  export: (client, claim) => `#/clients/${client}/claims/${claim}/export`,

  /** Where work on a claim goes on. */
  claim(client, claim) {
    if (claim.status !== "Draft") return places.export(client, claim.id);
    return claim.needs_filling ? places.files(client, claim.id) : places.review(client, claim.id);
  },
};

export const go = (place) => { location.hash = place; };

/** The parts of the address, and draws the screen again when it changes. */
export function usePlace() {
  const read = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [place, setPlace] = useState(read);
  useEffect(() => {
    const changed = () => { setPlace(read()); scrollTo(0, 0); };
    addEventListener("hashchange", changed);
    if (read().join() !== place.join()) changed(); // it changed while the page was opening
    return () => removeEventListener("hashchange", changed);
  }, []);
  return place;
}
