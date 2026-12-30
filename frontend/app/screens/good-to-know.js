// The lists of the export summary, in words
import { count, writeAmount, writeDate } from "../write.js";

const about = ({ number, name }) => `${number}, ${name}`;

/** Each list that has something in it. */
export function goodToKnow(summary) {
  const lists = [
    ["Left out by you", summary.left_out.map((one) => `${about(one.about)}: ${writeAmount(one.value)}, tax ${writeAmount(one.tax)}`)],
    ["Rates changed to 2B's", summary.rates_changed.map((one) => `${about(one.about)}: register ${one.old}, now ${one.new}`)],
    ["Close matches", summary.close_matches.map((one) => `${about(one.about)}: ${one.register_number || "no number"} in the register`)],
    ["Entered more than once in the register, used once", summary.repeats_removed.map((one) => `${about(one.about)}: ${one.times} times`)],
    ["Changed from 2B", summary.values_changed.map((one) => `${about(one.about)}: ${one.column} was ${one.old || "blank"}, now ${one.new || "blank"}`)],
    ["In the register, not in 2B", summary.only_in_register.map((one) => `${[one.number || "No number", one.party].filter(Boolean).join(", ")}: ${writeAmount(one.value)}`)],
    ["2B dates the register doesn't cover", summary.dates_not_covered.map(writeDate)],
    ["Rows in other 2B sheets, not used", summary.other_rows.map((one) => `${one.month}, ${one.sheet}${one.kind ? `, ${one.kind}` : ""}: ${count(one.count, "row")}`)],
    ["Amended in a later 2B", summary.amended.map((one) => `${about(one.about)}: in ${one.sheet} of ${one.month}`)],
    ["Credit notes with a smaller ITC reduction", summary.smaller_reductions.map((one) => `${about(one.about)}: tax ${writeAmount(one.full_tax)}, used ${writeAmount(one.used)}`)],
    ["Unreadable cells, left blank", summary.counted_as_blank.map((one) => `${one.file}, ${one.sheet}, row ${one.row}, ${one.column}: ${one.text}`)],
  ];
  return lists.filter(([, lines]) => lines.length).map(([title, lines]) => ({ title, lines, number: lines.length }));
}
