// The Account button: who's signed in, the last backup, a new password, and signing out
import { AddBox } from "../add.js";
import { api } from "../api.js";
import { html, useRef, useState } from "../lib.js";
import { Icon, Pop, say, sayProblem } from "../parts.js";
import { writeDate } from "../write.js";
import { Typed } from "./sign-in.js";

export function AccountButton() {
  const button = useRef();
  const [account, setAccount] = useState(null); // while its list is open
  const [changing, setChanging] = useState(false);
  const open = async () => setAccount(account ? null : await api.get("/sign-in"));
  const signOut = async () => {
    try {
      await api.remove("/sign-in");
      dispatchEvent(new Event("signed-out"));
    } catch (problem) {
      sayProblem(problem);
    }
  };
  const backup = account?.last_backup ? `Backed up on ${writeDate(account.last_backup.slice(0, 10))}` : "No backup yet";
  return html`
    <button type="button" ref=${button} class="b" data-tip="account" aria-haspopup="true" aria-expanded=${Boolean(account)} onClick=${open}><${Icon} name="person" />Account</button>
    ${account && html`<${Pop} title=${`${account.email}. ${backup}`} anchor=${button.current} onClose=${() => setAccount(null)}
      items=${[{ text: "Change password", go: () => { setAccount(null); setChanging(true); } }, { text: "Sign out", go: signOut }]} />`}
    ${changing && html`<${ChangePassword} onClose=${() => setChanging(false)} />`}`;
}

function ChangePassword({ onClose }) {
  const box = useRef();
  const change = async () => {
    const typed = Object.fromEntries(new FormData(box.current.closest("form")));
    await api.put("/sign-in/password", typed);
    onClose();
    say("Password changed");
  };
  return html`
    <${AddBox} title="Change password" action="Change" names=${["old", "password"]} onClose=${onClose} onAdd=${change}>
      ${(problem) => html`<div class="stack" ref=${box}>
        <${Typed} name="old" label="Password now" autocomplete="current-password" problem=${problem} />
        <${Typed} name="password" label="New password" autocomplete="new-password" problem=${problem} /></div>`}<//>`;
}
