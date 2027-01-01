// The lists of the export summary, in words
import { count, writeAmount, writeDate } from "../write.js";

/** B2C-Small has no numbers, and GSTR-1 no names. */
const about = ({ number, type, name }) => [number || type, name].filter(Boolean).join(", ");

/** Those that both sides have. `file` is the portal's, and `tax` the name of the list of what was taken from it. */
const ofBoth = (summary, file, tax) => [
  ["Left out by you", summary.left_out.map((one) => `${about(one.about)}: ${writeAmount(one.value)}, tax ${writeAmount(one.tax)}`)],
  [tax, summary.rates_changed.map((one) => `${about(one.about)}: register ${one.old}, now ${one.new}`)],
  ["Close matches", summary.close_matches.map((one) => `${about(one.about)}: ${one.register_number || "no number"} in the register`)],
  ["Entered more than once in the register, used once", summary.repeats_removed.map((one) => `${about(one.about)}: ${one.times} times`)],
  [`Changed from ${file}`, summary.values_changed.map((one) => `${about(one.about)}: ${one.column} was ${one.old || "blank"}, now ${one.new || "blank"}`)],
  [`In the register, not in ${file}`, summary.only_in_register.map((one) => `${[one.number || "No number", one.party].filter(Boolean).join(", ")}: ${writeAmount(one.value)}`)],
  [`${file} dates the register doesn't cover`, summary.dates_not_covered.map(writeDate)],
];
const unreadable = (summary) => ["Unreadable cells, left blank", summary.counted_as_blank.map((one) => `${one.file}, ${one.sheet}, row ${one.row}, ${one.column}: ${one.text}`)];

/** Each list that has something in it. */
const filled = (lists) => lists.filter(([, lines]) => lines.length).map(([title, lines]) => ({ title, lines, number: lines.length }));

export function ofInward(summary) {
  return filled([
    ...ofBoth(summary, "2B", "Rates changed to 2B's"),
    ["Rows in other 2B sheets, not used", summary.other_rows.map((one) => `${one.month}, ${one.sheet}${one.kind ? `, ${one.kind}` : ""}: ${count(one.count, "row")}`)],
    ["Amended in a later 2B", summary.amended.map((one) => `${about(one.about)}: in ${one.sheet} of ${one.month}`)],
    ["Credit notes with a smaller ITC reduction", summary.smaller_reductions.map((one) => `${about(one.about)}: tax ${writeAmount(one.full_tax)}, used ${writeAmount(one.used)}`)],
    unreadable(summary),
  ]);
}

export function ofOutward(summary) {
  return filled([
    ...ofBoth(summary, "GSTR-1", "GSTR-1's tax used"),
    ["Buyer's GSTIN differs", summary.other_gstins.map((one) => `${about(one.about)}: ${one.about.gstin} in GSTR-1, ${one.register_gstin || "blank"} in the register`)],
    ["HSNs given by you", summary.hsns_given.map((one) => `${one.item || about(one.about)}: ${one.hsn}, ${count(one.rows, "row")}`)],
    ["Only at 0%, not in 1A", summary.without_tax.map((one) => `${about(one.about)}: ${writeAmount(one.value)}`)],
    ["Other GSTR-1 tables, not used", summary.other_tables.map((one) => `${one.month}, ${one.name}: ${count(one.documents, "document")}, ${writeAmount(one.value)}`)],
    unreadable(summary),
  ]);
}
