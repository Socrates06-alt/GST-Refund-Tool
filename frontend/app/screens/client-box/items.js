// The outward master, the client's items: the HSN of each one they sell, if their sales register doesn't have it
import { html } from "../../lib.js";
import { SavedList } from "./saved-list.js";

const COLUMNS = [
  { name: "item", label: "Item", placeholder: "Item", width: "400px" },
  { name: "hsn", label: "HSN/SAC", placeholder: "HSN", width: "130px", inputmode: "numeric" },
];

export const Items = ({ path, list, tabs }) => html`
  <${SavedList} path=${`${path}/items`} list=${list} tabs=${tabs} columns=${COLUMNS} tip="add-item" words=${{ empty: "No items yet", added: "Item added" }} width="900px" />`;
