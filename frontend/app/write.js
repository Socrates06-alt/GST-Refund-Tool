// How months, dates and amounts are written on the screens
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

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

// The browser's month box uses 2025-03
export const toMonthBox = (month) => (month ? `${month.slice(2)}-${month.slice(0, 2)}` : "");
export const fromMonthBox = (text) => (text ? text.slice(5) + text.slice(0, 4) : null);

/** 2025-03-04 gives 04-03-2025. */
export const writeDate = (date) => (date ? date.split("-").reverse().join("-") : "");

/** 123456.5 gives 1,23,456.50. Works on the text, so nothing is rounded. */
export function writeAmount(amount) {
  const [, minus, whole, paise = ""] = /^(-?)(\d+)\.?(\d*)$/.exec(String(amount));
  const grouped = whole.replace(/(\d)(?=(\d\d)+\d$)/g, "$1,");
  return `${minus}${grouped}.${paise.slice(0, 2).padEnd(2, "0")}`;
}

export const isZero = (amount) => /^-?0*\.?0*$/.test(String(amount));
export const count = (number, one, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;
