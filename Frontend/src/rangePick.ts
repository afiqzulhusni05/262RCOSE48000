/** The date-range calendar's rules: the first tap is the start, the second the end. Tested in rangePick.test.ts. */

export interface Range { start: string; end: string } // YYYY-MM-DD, "" = not chosen

/** The range after tapping a day. A finished range starts over; a day before the start becomes the new start. */
export function pick(range: Range, day: string): Range {
  if (!range.start || range.end) return { start: day, end: "" };
  if (day < range.start) return { start: day, end: "" };
  return { start: range.start, end: day }; // the same day twice: a one-day trip
}

const pad = (n: number) => String(n).padStart(2, "0");

/** A month as weeks of 7 days (Sunday first); days outside the month are "". month: 0–11. */
export function monthGrid(year: number, month: number): string[][] {
  const first = new Date(year, month, 1).getDay();
  const count = new Date(year, month + 1, 0).getDate();
  const cells = [...Array(first).fill(""), ...Array.from({ length: count }, (_, i) => `${year}-${pad(month + 1)}-${pad(i + 1)}`)];
  while (cells.length % 7) cells.push("");
  return Array.from({ length: cells.length / 7 }, (_, w) => cells.slice(w * 7, w * 7 + 7));
}

/** Where a day sits in the range (or in the range being chosen, up to the hovered day). */
export function dayState(range: Range, day: string, hover = ""): "start" | "end" | "single" | "between" | "" {
  const end = range.end || (range.start && hover >= range.start ? hover : "");
  if (day === range.start && (!end || end === range.start)) return range.start ? "single" : "";
  if (day === range.start) return "start";
  if (end && day === end) return "end";
  if (end && day > range.start && day < end) return "between";
  return "";
}

/** The month after (+1) or before (-1) a "YYYY-MM" month. */
export function addMonth(ym: string, by: number): string {
  const [y, m] = ym.split("-").map(Number);
  const d = new Date(y, m - 1 + by, 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}
