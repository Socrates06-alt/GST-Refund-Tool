// What opens under a button: a list here, and the calendar in calendar.js
import { Icon } from "./icon.js";
import { html, useEffect, useLayoutEffect, useRef } from "./lib.js";

const MOST = 480; // its greatest height
const OPENS = 200; // how long the mouse rests on a button before its list opens, in milliseconds
const CLOSES = 150; // and how long after it leaves. Enough to move from the button to the list

/**
 * Opens a list while the mouse is on its button. `show(button)` opens it and `hide()` closes it.
 * Give `over` to the button's onPointerMove, `leave` to its onPointerLeave, call `clicked` when it's
 * clicked, and give the whole to the Pop as `hover`. A list opened by a click is never replaced,
 * unless it `yields`. That one closes.
 */
export function useHover(show, hide) {
  const timer = useRef();
  const on = useRef(null); // the button already dealt with, until the mouse leaves it
  useEffect(() => () => clearTimeout(timer.current), []);
  const stay = () => clearTimeout(timer.current);
  const clicked = (button) => { stay(); on.current = button; };
  const over = ({ currentTarget: button, pointerType, buttons, movementX, movementY }) => {
    // While scrolling, buttons pass under a mouse that hasn't moved
    if (pointerType !== "mouse" || buttons || !(movementX || movementY) || on.current === button) return;
    clicked(button);
    timer.current = setTimeout(() => {
      if (button.matches(":hover") && !document.querySelector(".float:not(.hovered, .yields)")) {
        dispatchEvent(new Event("list-hovered"));
        show(button);
      } else on.current = null;
    }, OPENS);
  };
  const leave = () => {
    stay();
    on.current = null;
    timer.current = setTimeout(hide, CLOSES);
  };
  return { over, leave, clicked, stay };
}

/**
 * Opens under `anchor`, or above it if there's more room, and moves with it while the page or its
 * sheet is scrolled. Escape, a click elsewhere, or the anchor leaving the view closes it.
 * With `beside` it opens to the right if there's room, so the buttons below stay in reach.
 * With `hover`, from useHover, it also closes once the mouse leaves it.
 * With `yields` it closes once the mouse rests on a button that opens its list by itself.
 * With `quiet` the client goes on typing elsewhere, and Escape still closes it.
 */
export function Float({ box, kind, role, label, anchor, minWidth, beside, several, hover, quiet, yields, onKeys, onClose, children }) {
  const place = () => {
    const { top, right, bottom, left } = anchor.getBoundingClientRect();
    const { style, scrollHeight, offsetWidth } = box.current;
    if (beside && right + offsetWidth + 18 <= innerWidth) {
      const height = Math.min(MOST, scrollHeight + 2, innerHeight - 24);
      Object.assign(style, { top: `${Math.max(12, Math.min(top, innerHeight - height - 12))}px`, bottom: "auto", left: `${right + 6}px`, maxHeight: `${height}px` });
      return;
    }
    const below = innerHeight - bottom - 18;
    const above = top - 18;
    const under = below >= Math.min(MOST, scrollHeight + 2) || below >= above;
    style.top = under ? `${bottom + 4}px` : "auto";
    style.bottom = under ? "auto" : `${innerHeight - top + 4}px`;
    style.maxHeight = `${Math.min(MOST, under ? below : above)}px`;
    const last = innerWidth - offsetWidth - 12; // without room to the right, it ends where the button ends
    style.left = `${Math.max(12, left <= last ? left : Math.min(right - offsetWidth, last))}px`;
  };
  useLayoutEffect(place);
  useLayoutEffect(() => { // at once, as the next click can come before the screen is drawn
    const moved = (event) => {
      if (box.current.contains(event.target)) return;
      if (inView(anchor)) place();
      else onClose();
    };
    // A click, and not a press, so dragging a scrollbar or a finger only scrolls
    const clicked = ({ target }) => { if (!box.current.contains(target) && !anchor.contains(target)) onClose(); };
    // The keys are elsewhere while it's only hovered, or quiet
    const pressed = ({ key }) => { if ((hover || quiet) && key === "Escape") onClose(); };
    addEventListener("keydown", pressed);
    if (yields) addEventListener("list-hovered", onClose);
    addEventListener("scroll", moved, true);
    addEventListener("resize", place);
    addEventListener("click", clicked, true);
    return () => {
      removeEventListener("keydown", pressed);
      removeEventListener("list-hovered", onClose);
      removeEventListener("scroll", moved, true);
      removeEventListener("resize", place);
      removeEventListener("click", clicked, true);
    };
  });
  /** With the mouse over it, the wheel still moves the sheet, unless it has more of its own to show. */
  const wheel = (event) => {
    const sheet = anchor.closest(".scroll");
    const { scrollHeight, clientHeight } = box.current;
    if (!sheet || sheet.scrollHeight <= sheet.clientHeight || scrollHeight > clientHeight || event.ctrlKey) return;
    event.preventDefault();
    const size = event.deltaMode === 1 ? 16 : 1; // some browsers count in lines
    sheet.scrollBy(event.deltaX * size, event.deltaY * size);
  };
  const keys = (event) => {
    if (event.key === "Escape") { onClose(); (anchor.querySelector("button") ?? anchor).focus(); } else if (!onKeys(event)) return;
    event.preventDefault();
    event.stopPropagation();
  };
  return html`<div class=${`float ${kind}${hover ? " hovered" : ""}${yields ? " yields" : ""}`} role=${role} aria-label=${label} aria-multiselectable=${several} ref=${box} tabindex="-1" style=${{ minWidth }} onKeyDown=${keys} onWheel=${wheel}
    onPointerEnter=${hover?.stay} onPointerLeave=${hover?.leave}>${children}</div>`;
}

/** If any of it is on the screen, and not scrolled out of its sheet or under the headings. */
export function inView(anchor) {
  if (!anchor.isConnected) return false;
  const at = anchor.getBoundingClientRect();
  const sheet = anchor.closest(".scroll");
  const { top, right, bottom, left } = sheet?.getBoundingClientRect() ?? { top: 0, right: innerWidth, bottom: innerHeight, left: 0 };
  const headings = sheet?.querySelector("thead")?.offsetHeight ?? 0;
  return at.bottom > Math.max(0, top + headings) && at.top < Math.min(innerHeight, bottom) && at.right > left && at.left < right;
}

/**
 * A list. Each item: { text, sub, then, dot, count, picked, go, picks }. `picks` are small buttons below it,
 * each { text, sub, go }, and an item can have only those. With `choices` it's the list of a dropdown,
 * or with "several" one to tick many in, with a circle before each.
 * With `small` it's only as wide as its text. */
export function Pop({ title, label = title, anchor, items, choices, small, beside, hover, yields, onClose }) {
  const list = useRef();
  const letters = useRef({ typed: "", at: 0 });
  useLayoutEffect(() => {
    if (hover) return; // the client may be typing in a cell
    const box = list.current;
    box.focus({ preventScroll: true }); // and not its first item, so none looks picked
    const picked = box.querySelector("[aria-selected=true]");
    if (picked) box.scrollTop = picked.offsetTop - box.clientHeight / 2;
  }, [Boolean(hover)]);
  /** Gives true if the key was for the list. */
  const keys = ({ key, timeStamp }) => {
    const all = [...list.current.querySelectorAll("button")];
    const on = all.indexOf(document.activeElement);
    const at = on < 0 ? all.findIndex((one) => one.ariaSelected === "true") : on;
    let next;
    if (key === "Tab") { onClose(); anchor.focus(); }
    else if (key === "ArrowDown" || key === "ArrowRight") next = all[(at + 1) % all.length];
    else if (key === "ArrowUp" || key === "ArrowLeft") next = all.at(Math.max(at, 0) - 1);
    else if (key === "Home") next = all[0];
    else if (key === "End") next = all.at(-1);
    else if (choices && key.length === 1 && key !== " ") {
      const recent = timeStamp - letters.current.at < 800 ? letters.current.typed : "";
      letters.current = { typed: recent + key.toLowerCase(), at: timeStamp };
      next = all.find((one) => one.textContent.trim().toLowerCase().startsWith(letters.current.typed));
      if (!next) return false;
    } else return false;
    next?.focus();
    return true;
  };
  return html`
    <${Float} box=${list} kind=${`pop${choices ? " choices" : small ? " small" : ""}`} role=${choices ? "listbox" : "group"} label=${label} anchor=${anchor}
      minWidth=${choices ? `${anchor.offsetWidth}px` : null} several=${choices === "several" || null} beside=${beside} hover=${hover} yields=${yields} onKeys=${keys} onClose=${onClose}>
      ${title && html`<div class="title">${title}</div>`}
      ${items.map(({ text, sub, then, dot, count, picked, go, picks }) => html`
        ${text && html`<button type="button" class=${dot === "red" ? "red" : null} role=${choices ? "option" : null} aria-selected=${choices ? Boolean(picked) : null} onClick=${go}>
          ${choices === "several" ? html`<span class="circle" aria-hidden="true" />` : dot && html`<span class=${`dot ${dot}`} aria-hidden="true" />`}
          ${choices ? html`<span class="grow">${text}</span>${(sub || count) && html`<span class="soft">${sub || count}</span>`}${picked && choices !== "several" && html`<${Icon} name="tick" size="14" />`}` : html`<span><strong>${text}</strong>${sub && html`<small>${sub}</small>`}${then && html`<small>${then}</small>`}</span>`}
        </button>`}
        ${picks?.length > 0 && html`<div class=${`picks${text ? "" : " of-row"}`}>${picks.map((one) => html`
          <button type="button" class="b" onClick=${one.go}>${one.text}${one.sub && html`<span class="soft">${one.sub}</span>`}</button>`)}</div>`}`)}
    <//>`;
}
