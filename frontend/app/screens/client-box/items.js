// The outward master, the client's items: the HSN of each one they sell
import { html } from "../../lib.js";
import { SavedList } from "./saved-list.js";
import { UploadMaster, useOrder } from "./upload.js";

const COLUMNS = [
  { name: "item", label: "Item", placeholder: "Item", width: "400px" },
  { name: "hsn", label: "HSN/SAC", placeholder: "HSN", width: "130px", inputmode: "numeric" },
];

export function Items({ path, list, tabs }) {
  const [rows, sort] = useOrder(list.value);
  const uploaded = (next) => { list.set(next); sort(next); };
  return html`
    <${SavedList} path=${`${path}/items`} list=${list} rows=${rows} tabs=${tabs} columns=${COLUMNS} tip="add-item" words=${{ empty: "No items yet", added: "Item added" }} width="900px"
      button=${html`<${UploadMaster} path=${`${path}/items/file`} tip="upload-items" onRows=${uploaded} />`} />`;
}
