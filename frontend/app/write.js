// How months, dates and amounts are written on the screens
export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/** 032025 gives March 2025. */
export const monthName = (month) => `${MONTHS[month.slice(0, 2) - 1]} ${month.slice(2)}`;

/** Every month from the first to the last, as 032025. */
export function monthsBetween(first, last) {
  const count = (month) => month.slice(2) * 12 + (month.slice(0, 2) - 1);
  return Array.from({ length: count(last) - count(first) + 1 }, (_, n) => {
    const at = count(first) + n;
    return String((at % 12) + 1).padStart(2, "0") + Math.floor(at / 12);
  });
}

/** Today, as 2026-12-29. */
export function today() {
  const now = new Date();
  return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((part) => String(part).padStart(2, "0")).join("-");
}

/** 032025 or 03-2025 gives 2025-03, and anything that isn't a month gives null. */
export function readMonth(text) {
  const [, month, year] = /^\s*(0[1-9]|1[0-2])-?(\d{4})\s*$/.exec(text ?? "") ?? [];
  return month ? `${year}-${month}` : null;
}

/** 2025-03-04 gives 04-03-2025, and 2025-03 gives 03-2025. */
export const writeDate = (date) => (date ? date.split("-").reverse().join("-") : "");

/** 04-03-2025 gives 2025-03-04, and anything that isn't a date gives null. */
export function readDate(text) {
  const [, day, month, year] = /^\s*(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4})\s*$/.exec(text) ?? [];
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCDate() === Number(day) ? date.toISOString().slice(0, 10) : null;
}

/** 123456.5 gives 1,23,456.50. Works on the text, so nothing is rounded. */
export function writeAmount(amount) {
  const [, minus, whole, paise = ""] = /^(-?)(\d+)\.?(\d*)$/.exec(String(amount));
  const grouped = whole.replace(/(\d)(?=(\d\d)+\d$)/g, "$1,");
  return `${minus}${grouped}.${paise.slice(0, 2).padEnd(2, "0")}`;
}

export const isZero = (amount) => /^-?0*\.?0*$/.test(String(amount));
export const count = (number, one, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;
