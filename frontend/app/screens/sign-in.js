// Signing in. On one's own computer, the first time, it's where the email and password are chosen
import { Problem, api } from "../api.js";
import { html, useEffect, useRef, useState } from "../lib.js";
import { ErrorLine, Field, sayProblem } from "../parts.js";

/** A box for an email or a password. The browser can fill it from what it has saved, so it's read from the form itself. */
export const Typed = ({ name, label, type = "password", autocomplete, problem }) => html`
  <${Field} id=${`sign-${name}`} label=${label} error=${problem?.of(name)}>
    <input id=${`sign-${name}`} name=${name} type=${type} autocomplete=${autocomplete} autocapitalize="off" spellcheck=${false}
      class=${`f${problem?.of(name) ? " bad" : ""}`} aria-invalid=${Boolean(problem?.of(name))} /><//>`;

export function SignIn({ isNew, onSignedIn }) {
  const form = useRef();
  const [problem, setProblem] = useState(null);
  const [sending, setSending] = useState(false);
  useEffect(() => form.current.querySelector("input").focus(), []);
  const send = async (event) => {
    event.preventDefault();
    setSending(true);
    try {
      onSignedIn(await api.post(isNew ? "/sign-in/first" : "/sign-in", Object.fromEntries(new FormData(form.current))));
    } catch (error) {
      if (error instanceof Problem) setProblem(error);
      else sayProblem(error);
      setSending(false);
    }
  };
  const general = problem?.errors.find((error) => !error.field);
  return html`
    <div class="page sign-in">
      <main class="card padded stack">
        <h1>GST refund tool</h1>
        <form ref=${form} class="stack" noValidate onSubmit=${send}>
          <${Typed} name="email" label="Email" type="email" autocomplete="username" problem=${problem} />
          <${Typed} name="password" label=${isNew ? "New password, for this tool" : "Password"} autocomplete=${isNew ? "new-password" : "current-password"} problem=${problem} />
          ${general && html`<${ErrorLine} error=${general} />`}
          <button type="submit" class="b dark" disabled=${sending}>${isNew ? "Create account" : "Sign in"}</button>
        </form>
      </main>
    </div>`;
}
