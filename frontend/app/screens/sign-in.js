// Signing in. On one's own computer, accounts are created here too
import { Problem, api } from "../api.js";
import { html, useEffect, useRef, useState } from "../lib.js";
import { ErrorLine, Field, Icon, sayProblem } from "../parts.js";

/**
 * A box for an email or a password. The browser can fill it from what it has saved, so it's read from the form itself.
 * A password has an eye at its end, which shows it.
 */
export function Typed({ name, label, type = "password", autocomplete, problem }) {
  const [shown, setShown] = useState(false);
  const isPassword = type === "password";
  return html`
  <${Field} id=${`sign-${name}`} label=${label} error=${problem?.of(name)}>
    <div class=${isPassword ? "secret" : null}>
      <input id=${`sign-${name}`} name=${name} type=${shown ? "text" : type} autocomplete=${autocomplete} autocapitalize="off" spellcheck=${false}
        class=${`f${problem?.of(name) ? " bad" : ""}`} aria-invalid=${Boolean(problem?.of(name))} />
      ${isPassword && html`<button type="button" aria-label=${shown ? "Hide it" : "Show it"} title=${shown ? "Hide it" : "Show it"} onClick=${() => setShown(!shown)}><${Icon} name=${shown ? "eye-off" : "eye"} /></button>`}
    </div><//>`;
}

export function SignIn({ canAdd, isNew, onSignedIn }) {
  const [creating, setCreating] = useState(isNew);
  const form = useRef();
  const [problem, setProblem] = useState(null);
  const [sending, setSending] = useState(false);
  useEffect(() => form.current.querySelector("input").focus(), []);
  const turn = () => { setCreating(!creating); setProblem(null); };
  const send = async (event) => {
    event.preventDefault();
    setSending(true);
    try {
      onSignedIn(await api.post(creating ? "/sign-in/new" : "/sign-in", Object.fromEntries(new FormData(form.current))));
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
          <${Typed} name="password" label=${creating ? "New password, for this tool" : "Password"} autocomplete=${creating ? "new-password" : "current-password"} problem=${problem} />
          ${general && html`<${ErrorLine} error=${general} />`}
          <button type="submit" class="b dark" disabled=${sending}>${creating ? "Create account" : "Sign in"}</button>
          ${canAdd && !isNew && html`<button type="button" class="b" onClick=${turn}>${creating ? "Back to sign in" : "Create account"}</button>`}
        </form>
      </main>
    </div>`;
}
