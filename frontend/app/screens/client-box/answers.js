// The client's 17(5) list: whether ITC is blocked for an HSN
import { html } from "../../lib.js";
import { SavedList } from "./saved-list.js";

const COLUMNS = [
  { name: "hsn", label: "HSN/SAC", placeholder: "HSN", width: "130px", inputmode: "numeric" },
  { name: "item", label: "Item", placeholder: "Item", width: "360px" },
  { name: "answer", label: "17(5) answer", width: "160px", options: ["No", "Yes", "Partially"] },
];

export const Answers = ({ path, list, tabs }) => html`
  <${SavedList} path=${`${path}/blocked-credit`} list=${list} tabs=${tabs} columns=${COLUMNS} tip="add-answer" words=${{ empty: "No answers yet", added: "Answer added" }} width="1000px" />`;
