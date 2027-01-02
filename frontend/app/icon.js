// The icons, all drawn in the same line
import { html } from "./lib.js";

const ICONS = {
  plus: "M8 3v10M3 8h10",
  bin: "M2.5 4.5h11M6 4.5V3h4v1.5M4 4.5l.6 8.5h6.8l.6-8.5M6.7 7v3.7M9.3 7v3.7",
  upload: "M8 10.5V3M5 5.8L8 3l3 2.8M3 10.5V13h10v-2.5",
  download: "M8 3v7.5M5 7.7l3 2.8 3-2.8M3 10.5V13h10v-2.5",
  undo: "M6 3L3 6l3 3M3 6h6.5a3.5 3.5 0 010 7H7",
  recheck: "M12.9 3v3.3H9.6M12.7 6.2A5 5 0 1 0 12.8 9.4",
  person: "M8 8a2.7 2.7 0 100-5.4A2.7 2.7 0 008 8zM2.8 13.4c.5-2.2 2.6-3.4 5.2-3.4s4.7 1.2 5.2 3.4",
  next: "M3 8h10M9 4l4 4-4 4",
  back: "M13 8H3M7 4L3 8l4 4",
  down: "M4 6.2l4 4 4-4",
  open: "M6.2 4l4 4-4 4",
  calendar: "M3 4.5h10v8.7H3zM3 7.4h10M5.7 2.8v2.6M10.3 2.8v2.6",
  left: "M10 4L6 8l4 4",
  right: "M6 4l4 4-4 4",
  tick: "M3 8.5l3.3 3.3L13 5",
  info: "M8 7.4v3.9M8 4.7v.1M8 1.8a6.2 6.2 0 100 12.4A6.2 6.2 0 008 1.8z",
  help: "M6.2 6.2a1.9 1.9 0 113 1.6c-.8.5-1.2.9-1.2 1.6M8 11.5v.1",
  warning: "M8 4.5v4.2M8 11.3v.1M8 1.8a6.2 6.2 0 100 12.4A6.2 6.2 0 008 1.8z",
  close: "M4 4l8 8M12 4l-8 8",
  filter: "M2.5 3.2h11L9.6 8v4.8L6.4 11V8z",
  columns: "M2.5 3.5h11v9h-11zM6.2 3.5v9M9.8 3.5v9",
  eye: "M1.8 8S4 3.8 8 3.8 14.2 8 14.2 8 12 12.2 8 12.2 1.8 8 1.8 8zM8 9.8a1.8 1.8 0 100-3.6 1.8 1.8 0 000 3.6z",
  "eye-off": "M1.8 8S4 3.8 8 3.8 14.2 8 14.2 8 12 12.2 8 12.2 1.8 8 1.8 8zM8 9.8a1.8 1.8 0 100-3.6 1.8 1.8 0 000 3.6zM3 13L13 3",
  search: "M7 2.5a4.5 4.5 0 100 9 4.5 4.5 0 000-9zM10.4 10.4L13.5 13.5",
};
export const Icon = ({ name, size = 16 }) => html`<svg aria-hidden="true" width=${size} height=${size} viewBox="0 0 16 16" fill="none"
  stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" style="flex: none"><path d=${ICONS[name]} /></svg>`;
