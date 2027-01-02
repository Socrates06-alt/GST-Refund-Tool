// Keeps the last screen in view until the next one is ready, so the page is never blank
import { html, useLayoutEffect, useRef, useState } from "./lib.js";

let newest = ""; // the screen that was asked for last
let said = {}; // what a screen last said it's doing: { screen, text }
let changed = () => {};
const waiting = new Map(); // parts that are still loading, and the screen each is on
const isReady = (screen) => ![...waiting.values()].includes(screen);

/** In place of what's still loading. `text` is for work that takes long, and it's shown at once. */
export function Wait({ text }) {
  const mine = useRef(newest).current;
  if (text) said = { screen: mine, text };
  const shown = said.screen === mine && said.text;
  useLayoutEffect(() => {
    if (shown) return undefined;
    const part = {};
    waiting.set(part, mine);
    return () => { waiting.delete(part); changed(); };
  }, [Boolean(shown)]);
  return shown ? html`<div class="page waiting"><main aria-live="polite">${shown}…</main></div>` : null;
}

/** `id` is another one for another screen, and `place` also changes inside a screen. */
export function Stage({ id, place, children }) {
  const inView = useRef(null); // { id, children }, once it has been ready
  const [, draw] = useState(0);
  if (id !== newest && inView.current && !isReady(inView.current.id)) inView.current = null; // it has nothing to show
  if (id === inView.current?.id) inView.current.children = children;
  if (id !== newest) said = {};
  newest = id;
  const old = inView.current?.id === id ? null : inView.current;

  useLayoutEffect(() => {
    // After everything drawn together with it, as one part that's ready can have another that isn't
    changed = () => queueMicrotask(() => {
      if (id !== newest || inView.current?.id === id || !isReady(id)) return;
      inView.current = { id, children };
      draw((n) => n + 1);
    });
    changed();
  });
  useLayoutEffect(() => { if (!old) scrollTo(0, 0); }, [place, Boolean(old)]);
  const drawn = [html`<div key=${id}>${children}</div>`];
  if (old) drawn.push(html`<div key=${old.id} class="leaving" inert>${old.children}</div>`); // it can't be clicked any more
  return drawn; // with nothing in place of the old one, or it would be drawn from the start
}
