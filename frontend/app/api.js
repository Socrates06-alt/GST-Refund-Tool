// Every request to the backend. An answer that isn't good becomes a Problem, with its errors.

const WAIT = 350; // between two looks at background work
const UNREACHABLE = { name: "Can't reach the tool", line: "Check that its window is still open, then try again", field: "" };

export class Problem extends Error {
  constructor(status, errors, reference) {
    super(errors[0].name);
    Object.assign(this, { status, errors, reference });
  }

  /** The first error in one line, to show at the bottom of the screen. */
  get text() {
    const { name, line } = this.errors[0];
    return `${name}. ${line}${this.reference ? `. Problem no. ${this.reference}` : ""}`;
  }

  /** The error of one cell, if it has one. */
  of(field) {
    return this.errors.find((error) => error.field === field);
  }
}

async function ask(method, path, body) {
  const wanted = { method };
  if (body instanceof FormData) wanted.body = body;
  else if (body !== undefined) {
    wanted.body = JSON.stringify(body);
    wanted.headers = { "Content-Type": "application/json" };
  }
  let answer, found;
  try {
    answer = await fetch(`api${path}`, wanted);
    found = answer.status === 204 ? null : await answer.json();
  } catch {
    throw new Problem(0, [UNREACHABLE]);
  }
  // Signed out meanwhile, so main.js shows the sign-in screen
  if (answer.status === 401) dispatchEvent(new Event("signed-out"));
  if (!answer.ok) throw new Problem(answer.status, found.errors, found.reference);
  return found;
}

export const api = {
  /** A filter that's a list is sent once for each of its values. */
  get(path, filters = {}) {
    const each = Object.entries(filters).flatMap(([name, value]) => [value].flat().map((one) => [name, one]));
    return ask("GET", each.length ? `${path}?${new URLSearchParams(each)}` : path);
  },
  post: (path, body) => ask("POST", path, body),
  put: (path, body) => ask("PUT", path, body),
  patch: (path, body) => ask("PATCH", path, body),
  remove: (path, seen) => ask("DELETE", seen === undefined ? path : `${path}?seen=${seen}`),

  sendFile(path, file, more = {}) {
    const form = new FormData();
    form.append("file", file);
    for (const [name, value] of Object.entries(more)) form.append(name, value);
    return ask("POST", path, form);
  },

  /** Waits for background work to finish. `tell` gets each step, such as "Reading the file". */
  async finish(claim, job, tell = () => {}) {
    while (job.status === "Waiting" || job.status === "Working") {
      tell(job.step);
      await new Promise((done) => setTimeout(done, WAIT));
      job = await ask("GET", `${claim}/jobs/${job.id}`);
    }
    if (job.status === "Failed") throw new Problem(422, job.errors);
  },
};
