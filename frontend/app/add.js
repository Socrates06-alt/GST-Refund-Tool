// The pop-up that every Add button opens, and Suggestions
import { Icon } from "./icon.js";
import { Problem } from "./api.js";
import { html, useLayoutEffect, useRef, useState } from "./lib.js";
import { Cell, ErrorLine, Field, sayProblem } from "./parts.js";

/** A dropdown is a button, which says "Pick one" while it's blank. */
const isBlank = (box) => (box.matches("button") ? Boolean(box.querySelector(".none")) : !box.value);

/** Opens over the screen, with a cross to close it. `counter` is shown beside the title. */
export function PopUp({ title, counter, wide, onClose, children }) {
  const box = useRef();
  useLayoutEffect(() => {
    const before = document.activeElement;
    box.current.showModal();
    [...box.current.querySelectorAll(".f")].find(isBlank)?.focus();
    return () => before?.focus();
  }, []);
  return html`
    <dialog ref=${box} class=${wide ? "wide" : null} aria-label=${title} onCancel=${(event) => { event.preventDefault(); onClose(); }}>
      <div class="bar"><div class="group"><h2>${title}</h2>${counter !== undefined && html`<span role="status">${counter && html`<span class="pill">${counter}</span>`}</span>`}</div><button type="button" class="round" aria-label="Close" onClick=${onClose}><${Icon} name="close" /></button></div>
      ${children}
    </dialog>`;
}

/**
 * Nothing is wrong until Add is pressed. If it's refused then, each error is shown below its box.
 * `onAdd` gets the button, sends it, and closes the pop-up if that worked. The children are drawn by a function that
 * gets the problem. `action` is its button, which waits until it's `ready`. `names` are of the boxes that show their own errors. The rest come at the bottom.
 * The rest is as for a PopUp.
 */
export function AddBox({ title, action = "Add", ready = true, names = [], counter, wide, onAdd, onClose, children }) {
  const [problem, setProblem] = useState(null);
  const [saving, setSaving] = useState(false);
  const add = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await onAdd(event.submitter);
    } catch (error) {
      if (error instanceof Problem) setProblem(error);
      else sayProblem(error);
    }
    setSaving(false);
  };
  const others = problem?.errors.filter((error) => !names.includes(error.field)) ?? [];
  return html`
    <${PopUp} title=${title} counter=${counter} wide=${wide} onClose=${onClose}>
      <form noValidate onSubmit=${add}>
        ${children(problem)}
        ${others.length > 0 && html`<div>${others.map((error) => html`<${ErrorLine} error=${error} />`)}</div>`}
        <div class="bar" style="justify-content: flex-end"><button type="submit" class="b dark" disabled=${saving || !ready}>${action}</button></div>
      </form>
    <//>`;
}

/** What's typed so far. `now()` gives it at once, even before the screen is drawn again. */
export function useTyped(start) {
  const [typed, setTyped] = useState(start);
  const latest = useRef(start);
  const type = (name, text) => {
    latest.current = { ...latest.current, [name]: text };
    setTyped(latest.current);
  };
  return { typed, type, now: () => latest.current };
}

/** A box for each column, with its name above. `onType` can give a promise, as for a Cell. */
export const Fields = ({ columns, values, problem, onType }) => html`
  <div class="fields">${columns.map(({ name, label, ...cell }) => html`
    <${Field} key=${name} id=${`new-${name}`} label=${label} error=${problem?.of(name)}>
      <${Cell} ...${cell} id=${`new-${name}`} label=${label} width=${undefined} value=${values[name] ?? ""} bad=${problem?.of(name)} onSave=${async (text) => onType(name, text)} /><//>`)}
  </div>`;
