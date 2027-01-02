// The rows of the sheet. Only the pages in view are loaded, and changes are sent one at a time.
import { api } from "../../api.js";
import { useEffect, useRef, useState } from "../../lib.js";
import { sayProblem } from "../../parts.js";

const PAGE = 200; // rows loaded at once
const KEPT = 500; // the most rows kept, so the address of a request isn't too long

export class Sheet {
  constructor(path, redraw, only) {
    Object.assign(this, { path, redraw, only, picked: [], search: "", rows: new Map(), found: 0, counts: null, statuses: null, lastChange: null, toCorrect: [], toLeaveOut: 0, suggestions: 0 });
    this.view = [0, 1];
    this.kept = []; // ids of rows the client changed. They stay until the filter is changed
    this.loading = new Set(); // pages asked for
    this.asked = 0; // goes up when the rows shown must be loaded afresh
    this.queue = Promise.resolve();
  }

  row(id) {
    for (const row of this.rows.values()) if (row.id === id) return row;
    return null;
  }

  async #page(number) {
    return api.get(`${this.path}/rows`, { only: this.only, status: this.picked, search: this.search, keep: this.kept, start: number * PAGE, limit: PAGE });
  }

  #take(number, page) {
    page.rows.forEach((row, n) => this.rows.set(number * PAGE + n, row));
    Object.assign(this, { found: page.found, counts: page.counts, statuses: page.statuses, lastChange: page.last_change, toCorrect: page.to_correct, toLeaveOut: page.to_leave_out, suggestions: page.suggestions });
  }

  #pagesInView() {
    const [first, last] = this.view;
    const from = Math.floor(first / PAGE);
    const to = Math.floor(Math.max(first, last - 1) / PAGE);
    return Array.from({ length: to - from + 1 }, (_, n) => from + n);
  }

  /** The first rows. They're checked again first, if anything has changed since. */
  async open() {
    this.#take(0, await api.post(`${this.path}/open?only=${this.only}`));
  }

  /** Called while scrolling. Loads the rows in view that aren't here yet. */
  async show(first, last) {
    this.view = [first, last];
    const { asked } = this;
    if (!this.counts) return; // the first load is still on its way
    const wanted = this.#pagesInView().filter((page) => page * PAGE < this.found && !this.rows.has(page * PAGE) && !this.loading.has(page));
    await Promise.all(wanted.map(async (number) => {
      this.loading.add(number);
      try {
        const page = await this.#page(number);
        if (asked !== this.asked) return;
        this.#take(number, page);
        this.redraw();
      } finally {
        if (asked === this.asked) this.loading.delete(number);
      }
    }));
  }

  /** Loads the rows in view again. The old ones stay on the screen until then. */
  async reload() {
    const asked = ++this.asked;
    this.loading.clear();
    const numbers = this.#pagesInView();
    const pages = await Promise.all(numbers.map((number) => this.#page(number)));
    if (asked !== this.asked) return undefined;
    this.rows = new Map();
    pages.forEach((page, n) => this.#take(numbers[n], page));
    if (this.kept.length) return this.redraw(); // still working on them
    // Once the last row with a status is corrected, it's no longer picked. With none left, the whole tab is shown
    const left = this.picked.filter((name) => this.statuses[this.only].some((one) => one.name === name));
    if (left.length < this.picked.length) return this.filter({ picked: left });
    this.redraw();
    return undefined;
  }

  filter(change) {
    Object.assign(this, change, { kept: [], toLeaveOut: 0 });
    this.view = [0, 1];
    this.redraw(); // at once, so the next tick is added to this one
    return this.reload();
  }

  /**
   * Sends one change, after the ones before it are done, so each has the newest version of its row.
   * `request` gets the row as it is by then. Gives the answer, or null if it wasn't done. What went
   * wrong is shown here, or if it's `tell`ing, by whoever asked.
   */
  change(id, request, { tell = false } = {}) {
    const work = this.queue.then(async () => {
      try {
        const row = id === null ? null : this.row(id);
        if (id !== null && !row) return null; // it's gone since
        const answer = await request(row);
        this.#keep(answer, row);
        await this.#apply(answer);
        return answer;
      } catch (problem) {
        if (tell) throw problem;
        sayProblem(problem);
        if (problem.status) await this.reload(); // someone else may have changed it
        return null;
      }
    });
    this.queue = work.catch(() => {}); // the next one goes on
    return work;
  }

  /** The invoice's rows that are on the screen stay there, and so does one just added to it. */
  #keep({ rows, row: added }, changed) {
    const invoice = (changed ?? rows.find((row) => row.id === added))?.invoice_id;
    if (invoice === undefined) return;
    const ids = [...this.rows.values()].filter((row) => row.invoice_id === invoice).map((row) => row.id);
    this.kept = [...new Set([...this.kept, ...ids, ...(added ? [added] : [])])].slice(-KEPT);
  }

  /** Asks for something once the changes before it are done. */
  after(request) {
    return this.queue.then(request);
  }

  /** Checks every row again, after the changes before it are done. Gives how many rows it filled. */
  recheck() {
    const work = this.queue.then(async () => {
      const { filled } = await api.post(`${this.path}/recheck`);
      this.kept = [];
      await this.reload();
      return filled;
    });
    this.queue = work.catch(() => {});
    return work;
  }

  async #apply({ rows, invoices, counts, statuses, last_change: lastChange, suggestions }) {
    const moved = counts.All !== this.counts.All; // a row was added, removed or merged
    const byId = new Map(rows.map((row) => [row.id, row]));
    let gone = false;
    for (const [place, row] of this.rows) {
      if (byId.has(row.id)) this.rows.set(place, byId.get(row.id));
      else if (invoices.includes(row.invoice_id)) gone = true;
    }
    Object.assign(this, { counts, statuses, lastChange, suggestions });
    // With a filter or a search, other rows corrected with it may not belong here any more
    if (moved || gone || this.only !== "All" || this.picked.length || this.search) await this.reload();
    else this.redraw();
  }
}

/** `path` is of one side of the claim, and `only` which of its rows are shown first. */
export function useSheet(path, only) {
  const [, draw] = useState(0);
  const sheet = useRef();
  sheet.current ??= new Sheet(path, () => draw((n) => n + 1), only);
  useEffect(() => () => { sheet.current.redraw = () => {}; }, []);
  return sheet.current;
}
