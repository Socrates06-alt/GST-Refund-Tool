// The lists of the export summary, in words
import { count, writeAmount, writeDate } from "../write.js";

const about = ({ number, name }) => `${number}, ${name}`;

/** Each list that has something, and one sentence for those that have nothing. */
export function goodToKnow(summary) {
  const lists = [
    ["Left out by you", "left out", summary.left_out.map((one) => `${about(one.about)}: ${writeAmount(one.value)}, tax ${writeAmount(one.tax)}`)],
    ["Rates changed to 2B's", null, summary.rates_changed.map((one) => `${about(one.about)}: register ${one.old}, now ${one.new}`)],
    ["Close matches", null, summary.close_matches.map((one) => `${about(one.about)}: ${one.register_number || "no number"} in the register`)],
    ["Changed from 2B", "changed from 2B", summary.values_changed.map((one) => `${about(one.about)}: ${one.column} was ${one.old || "blank"}, now ${one.new || "blank"}`)],
    ["In the register, not in 2B", null, summary.only_in_register.map((one) => `${[one.number || "No number", one.party].filter(Boolean).join(", ")}: ${writeAmount(one.value)}`)],
    ["2B dates the register doesn't cover", null, summary.dates_not_covered.map(writeDate)],
    ["Rows in other 2B sheets, not used", null, summary.other_rows.map((one) => `${one.month}, ${one.sheet}${one.kind ? `, ${one.kind}` : ""}: ${count(one.count, "row")}`)],
    ["Amended in a later 2B", null, summary.amended.map((one) => `${about(one.about)}: in ${one.sheet} of ${one.month}`)],
    ["Credit notes with a smaller ITC reduction", null, summary.smaller_reductions.map((one) => `${about(one.about)}: tax ${writeAmount(one.full_tax)}, used ${writeAmount(one.used)}`)],
    ["Unreadable cells, left blank", "unreadable", summary.counted_as_blank.map((one) => `${one.file}, ${one.sheet}, row ${one.row}, ${one.column}: ${one.text}`)],
  ];
  const found = lists.filter(([, , lines]) => lines.length)
    .map(([title, , lines]) => ({ title, lines, number: lines.length }));
  const none = lists.filter(([, word, lines]) => word && !lines.length).map(([, word]) => word);
  const sentences = [
    none.length && `None ${none.length > 1 ? `${none.slice(0, -1).join(", ")} or ${none.at(-1)}` : none[0]}.`,
    !summary.has_register && "No register was uploaded.",
    summary.has_register && !summary.dates_not_covered.length && "The register covers every date in 2B.",
  ].filter(Boolean);
  return { found, nothing: sentences.join(" ") };
}
