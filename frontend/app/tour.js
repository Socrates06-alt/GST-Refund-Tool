// The tour for a new user: a small box that points at one button at a time
import { html, useEffect, useLayoutEffect, useRef, useState } from "./lib.js";
import { inView } from "./pop.js";

/**
 * What the box says, in the order it's shown. Each screen marks its buttons with data-tip and one of
 * these names. Each is shown once: on the first visit, or later, the first time that button is there.
 */
const TIPS = {
  // Clients
  "add-client": ["Add client", "Add each client once, with the GST name and GSTIN."],
  "open-client": ["Open", "Opens this client's claims, master and 17(5) list."],
  "remove-client": ["The bin", "Removes the client with everything saved for them. It asks first."],
  account: ["Account", "Change your password or sign out."],
  // Client box
  "tab-claims": ["Claims", "Every refund claim of this client, with its status."],
  "tab-master": ["Master", "What the tool fills 1A from, for purchases and for sales."],
  "tab-17(5) list": ["17(5) list", "Your answer for each HSN whose ITC may be blocked. It's used in every claim."],
  "earlier-claim": ["Add earlier claim", "Enter months claimed before using this tool, so none is claimed twice."],
  "master-side": ["Inward and Outward", "Inward has the category of each supplier's HSN. Outward has the HSN of each item sold."],
  "upload-master": ["Upload master", "An Excel file with the supplier's GSTIN and name, the HSN and the category."],
  "add-master": ["Add row", "Types in one more supplier and HSN."],
  "add-answer": ["Add row", "Types in one more HSN and its answer."],
  "upload-items": ["Upload master", "An Excel file with each item and its HSN."],
  "add-item": ["Add row", "Types in one more item and its HSN."],
  "correct-claim": ["Correct it", "Opens an exported claim again, as a draft."],
  "file-claim": ["Mark as filed", "Click it once the claim is filed on the GST portal. The claim is then locked."],
  "new-claim": ["New claim", "Starts a claim: files first, then the review, then the export."],
  // Files
  months: ["From and To", "The months of this claim. If you pick none, they come from the files."],
  "upload-files": ["Upload files", "Takes all the 2Bs, GSTR-1s, 3Bs and registers at once. The tool tells which is which."],
  "final-2b": ["Final 2B", "Tick it if this 2B was made after the IMS actions, and isn't the draft."],
  "own-register": ["Right registers", "A register doesn't show the client's GSTIN, so please check whose it is."],
  "with-3b": ["3B check", "Compares GSTR-3B with the other files, and on Export with 1A too. A difference doesn't stop you."],
  "due-date": ["Change due date", "Only if the 3B due date was extended. The time to claim is counted from it."],
  "to-review": ["Continue to review", "Fills 1A from the files, once every file is right."],
  // Review
  side: ["Inward and Outward", "The two sheets of 1A, and how many rows to correct in each."],
  status: ["Status", "Red must be corrected, grey is only a note, and green is ready. Click it to see why and what to do."],
  "show-rows": ["All, Errors, Ready", "Shows every row, only those to correct, or only those that are ready."],
  filter: ["Filter", "Shows only the statuses you tick, such as HSN missing. You can tick several."],
  "leave-out-all": ["Leave out all", "Leaves out every invoice with the errors you ticked. It asks first, and Undo brings them back."],
  "error-columns": ["Flagged", "Shows only the columns you need to correct, so there's less to scroll."],
  "add-row": ["Add row", "For an invoice that has more than one HSN or tax rate."],
  "use-suggestions": ["Suggestions", "Shows every HSN or category the tool suggests, and the invoices it goes on. You choose which to fill."],
  recheck: ["Recheck", "Checks every row again, after you change one of the client's lists."],
  undo: ["Undo", "Takes back your last change, then the one before it."],
  export: ["Export", "Shows the totals. You can open it before every error is corrected."],
  // Export
  totals: ["Totals", "Compares 1A with 2B and GSTR-1. Click a line to open it."],
  "to-correct": ["Rows to correct", "Opens the review with only the rows that have an error."],
  "good-to-know": ["Good to know", "What the tool noticed or changed. Click a line to see the invoices."],
  "reversals-read": ["Reversals", "The ITC reversed in GSTR-3B. It's filled if every month's 3B is uploaded, and you can change it."],
  reversals: ["No reversals", "Click it if GSTR-3B has no ITC reversed. If it has, type the amounts below."],
  "create-json": ["Create JSON", "Works once no row has an error. Saves the JSON on this computer, and marks the claim as exported."],
};

const GAP = 10; // between a button and the box
const EDGE = 12; // and between the box and the window's edge
const CALM = 250; // how long a screen must be still before the first box opens on it, in milliseconds

// --- What was shown, remembered on this computer -------------------------------------------

const read = () => {
  try { return { seen: [], ...JSON.parse(localStorage.getItem("tour")) }; } catch { return { seen: [] }; }
};
const kept = read(); // { seen, skipped }
let again = null; // the names still to show, if the client asked for this screen's tour

function keep(change) {
  Object.assign(kept, change);
  try { localStorage.setItem("tour", JSON.stringify(kept)); } catch { /* it's only for now then */ }
}
const isWanted = (name) => (again ? again.includes(name) : !kept.skipped && !kept.seen.includes(name));

/** The first one in view, as a sheet has the same button in every row. */
function buttonOf(name) {
  const all = [...document.querySelectorAll("[data-tip]")].filter((one) => one.dataset.tip === name && one.getClientRects().length && !one.closest("[inert]"));
  return all.find(inView) ?? all[0];
}

let start = () => {};
/** Shows this screen's tour again, even after Skip. */
export const showTour = () => start();

// --- The box -------------------------------------------------------------------------------

export function Tour() {
  const [now, setNow] = useState(null); // { name, number, of }
  const latest = useRef(null);
  const done = useRef(0); // shown so far on this screen
  const box = useRef();
  const ring = useRef();

  const show = (next) => {
    const { current } = latest;
    if (next?.name === current?.name && next?.number === current?.number && next?.of === current?.of) return;
    latest.current = next;
    setNow(next);
  };
  const place = () => {
    const button = latest.current && buttonOf(latest.current.name);
    if (!button || !box.current) return;
    const { top, bottom, left, width, height } = button.getBoundingClientRect();
    const { offsetWidth, offsetHeight } = box.current;
    const under = bottom + GAP + offsetHeight + EDGE <= innerHeight || top < offsetHeight + GAP + EDGE;
    // In line with the button, on the side where there's room
    const start = left + width / 2 < innerWidth / 2 ? left : left + width - offsetWidth;
    const visibility = inView(button) ? "visible" : "hidden";
    Object.assign(box.current.style, {
      visibility,
      top: `${under ? Math.min(bottom + GAP, innerHeight - offsetHeight - EDGE) : top - GAP - offsetHeight}px`,
      left: `${Math.max(EDGE, Math.min(start, innerWidth - offsetWidth - EDGE))}px`,
    });
    const side = button.matches("button, a, .tabs") ? 4 : 12; // plain text has no edge of its own
    Object.assign(ring.current.style, { visibility, top: `${top - 4}px`, left: `${left - side}px`, width: `${width + 2 * side}px`, height: `${height + 8}px` });
  };
  const look = () => {
    // It waits while something else is open over the screen
    if (document.querySelector("dialog[open], .float")) return show(null);
    const left = Object.keys(TIPS).filter((name) => isWanted(name) && buttonOf(name));
    if (!left.length) {
      done.current = 0;
      again = null;
      return show(null);
    }
    const name = left.includes(latest.current?.name) ? latest.current.name : left[0];
    show({ name, number: done.current + 1, of: done.current + left.length });
    return place();
  };
  start = () => {
    again = Object.keys(TIPS).filter(buttonOf);
    done.current = 0;
    latest.current = null;
    look();
  };
  const next = () => {
    const { name } = latest.current;
    if (!kept.seen.includes(name)) keep({ seen: [...kept.seen, name] });
    again = again?.filter((one) => one !== name) ?? null;
    done.current += 1;
    look();
  };
  const skip = () => {
    again = null;
    keep({ skipped: true });
    look();
  };

  useEffect(() => {
    let timer;
    const changed = (changes) => {
      if (changes.every(({ target }) => box.current?.contains(target))) return;
      clearTimeout(timer);
      if (latest.current) look();
      else timer = setTimeout(() => look(), CALM);
    };
    const moved = () => { done.current = 0; again = null; show(null); };
    // The button itself can be clicked meanwhile, and then it needs no explaining
    const clicked = ({ target }) => { if (latest.current && buttonOf(latest.current.name)?.contains(target)) next(); };
    const watcher = new MutationObserver(changed);
    watcher.observe(document.getElementById("app"), { childList: true, subtree: true, characterData: true });
    addEventListener("hashchange", moved);
    addEventListener("click", clicked, true);
    addEventListener("scroll", place, true);
    addEventListener("resize", place);
    return () => {
      clearTimeout(timer);
      watcher.disconnect();
      removeEventListener("hashchange", moved);
      removeEventListener("click", clicked, true);
      removeEventListener("scroll", place, true);
      removeEventListener("resize", place);
    };
  }, []);
  useLayoutEffect(() => {
    if (now) buttonOf(now.name)?.scrollIntoView({ block: "nearest" });
    place();
  }, [now?.name]);

  if (!now) return null;
  const [title, line] = TIPS[now.name];
  return html`
    <div class="ring" ref=${ring} aria-hidden="true" />
    <div class="tour" ref=${box} role="region" aria-label="Tour">
      <div aria-live="polite"><strong>${title}</strong><div>${line}</div></div>
      <div class="bar"><span class="soft">${now.number} of ${now.of}</span>
        <div class="group"><button type="button" class="b" onClick=${skip}>Skip</button>
          <button type="button" class="b dark" onClick=${next}>${now.number === now.of ? "Done" : "Next"}</button></div></div>
    </div>`;
}
