// The rows of the sheet. Only the pages in view are loaded, and changes are sent one at a time.
import { api } from "../../api.js";
import { useEffect, useRef, useState } from "../../lib.js";
import { sayProblem } from "../../parts.js";

const PAGE = 200; // rows loaded at once

export class Sheet {
  constructor(path, redraw) {
    Object.assign(this, { path: `${path}/inward`, redraw, only: "All", status: "", search: "", rows: new Map(), found: 0, counts: null, statuses: null, lastChange: null });
    this.view = [0, 1];
    this.loading = new Set(); // pages asked for
    this.asked = 0; // goes up when the rows shown must be loaded afresh
    this.queue = Promise.resolve();
  }

  row(id) {
    for (const row of this.rows.values()) if (row.id === id) return row;
    return null;
  }

  async #page(number) {
    return api.get(`${this.path}/rows`, { only: this.only, status: this.status, search: this.search, start: number * PAGE, limit: PAGE });
  }

  #take(number, page) {
    page.rows.forEach((row, n) => this.rows.set(number * PAGE + n, row));
    Object.assign(this, { found: page.found, counts: page.counts, statuses: page.statuses, lastChange: page.last_change });
  }

  #pagesInView() {
    const [first, last] = this.view;
    const from = Math.floor(first / PAGE);
    const to = Math.floor(Math.max(first, last - 1) / PAGE);
    return Array.from({ length: to - from + 1 }, (_, n) => from + n);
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
    // The last row with this status is corrected, so the rest of the tab is shown
    if (this.status && !this.statuses[this.only].some((one) => one.name === this.status)) return this.filter({ status: "" });
    this.redraw();
    return undefined;
  }

  filter(change) {
    Object.assign(this, change);
    this.view = [0, 1];
    return this.reload();
  }

  /**
   * Sends one change, after the ones before it are done, so each has the newest version of its row.
   * `request` gets the row as it is by then. Gives the answer, or null if it wasn't done.
   */
  change(id, request) {
    const work = this.queue.then(async () => {
      try {
        const row = id === null ? null : this.row(id);
        if (id !== null && !row) return null; // it's gone since
        const answer = await request(row);
        await this.#apply(answer);
        return answer;
      } catch (problem) {
        sayProblem(problem);
        if (problem.status) await this.reload(); // someone else may have changed it
        return null;
      }
    });
    this.queue = work.catch(() => {});
    return work;
  }

  async #apply({ rows, invoices, counts, statuses, last_change: lastChange }) {
    const moved = counts.All !== this.counts.All; // a row was added, removed or merged
    const byId = new Map(rows.map((row) => [row.id, row]));
    let gone = false;
    for (const [place, row] of this.rows) {
      if (byId.has(row.id)) this.rows.set(place, byId.get(row.id));
      else if (invoices.includes(row.invoice_id)) gone = true;
    }
    Object.assign(this, { counts, statuses, lastChange });
    // With a filter or a search, a corrected row may not belong here any more
    if (moved || gone || this.only !== "All" || this.status || this.search) await this.reload();
    else this.redraw();
  }
}

export function useSheet(path) {
  const [, draw] = useState(0);
  const sheet = useRef();
  sheet.current ??= new Sheet(path, () => draw((n) => n + 1));
  useEffect(() => () => { sheet.current.redraw = () => {}; }, []);
  return sheet.current;
}
