// What the two lists of the master share: their upload, and the order their rows are in
import { api } from "../../api.js";
import { html, useMemo, useState } from "../../lib.js";
import { FileButton, say, sayProblem } from "../../parts.js";
import { count } from "../../write.js";

/** Rows with an error come first, so they're found at once. */
const errorsFirst = (rows) => [...rows].sort((a, b) => Boolean(b.errors.length) - Boolean(a.errors.length)).map((row) => row.id);

/** The rows in an order that's kept while the client corrects, so none jumps away. New ones come at the top. */
export function useOrder(rows) {
  const [order, setOrder] = useState(() => errorsFirst(rows));
  const ordered = useMemo(() => {
    const byId = new Map(rows.map((row) => [row.id, row]));
    const known = order.filter((id) => byId.has(id));
    const old = new Set(known);
    return [...rows.filter((row) => !old.has(row.id)).reverse(), ...known.map((id) => byId.get(id))];
  }, [rows, order]);
  return [ordered, (next) => setOrder(errorsFirst(next))];
}

/** `onRows` gets every row of the list, once the file's are in it. */
export function UploadMaster({ path, tip, onRows }) {
  const [uploading, setUploading] = useState(false);
  const upload = async ([file]) => {
    setUploading(true);
    try {
      const { rows, counted_as_blank: unread } = await api.sendFile(path, file);
      onRows(rows);
      const wrong = rows.filter((row) => row.errors.length).length;
      say(`Master uploaded. ${wrong ? `${count(wrong, "row has an error", "rows have errors")}, shown first` : "Every row is ready"}${unread.length ? `. ${count(unread.length, "cell")} couldn't be read and left blank` : ""}`);
    } catch (problem) {
      sayProblem(problem);
    }
    setUploading(false);
  };
  return html`<${FileButton} tip=${tip} onFiles=${upload} disabled=${uploading}>${uploading ? "Reading the file" : "Upload master"}<//>`;
}
