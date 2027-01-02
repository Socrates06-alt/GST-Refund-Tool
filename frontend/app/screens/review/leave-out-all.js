// The button beside the filter that leaves out every invoice with the errors ticked. It asks once
import { html, useRef, useState } from "../../lib.js";
import { Pop } from "../../parts.js";

export function LeaveOutAll({ count, onLeaveOut }) {
  const button = useRef();
  const [asking, setAsking] = useState(false);
  return html`
    <button type="button" ref=${button} class="b" data-tip="leave-out-all" aria-haspopup="true" aria-expanded=${asking} onClick=${() => setAsking(!asking)}>Leave out all ${count}</button>
    ${asking && html`<${Pop} small title=${`Leave out ${count} invoices?`} anchor=${button.current} onClose=${() => setAsking(false)}
      items=${[{ text: "Yes, leave them out", go: () => { setAsking(false); onLeaveOut(); } }]} />`}`;
}
