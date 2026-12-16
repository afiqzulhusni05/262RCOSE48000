import { describe, expect, it } from "vitest";
import { addMonth, dayState, monthGrid, pick } from "./rangePick";

describe("pick", () => {
  it("takes the first tap as the start and the second as the end", () => {
    const a = pick({ start: "", end: "" }, "2026-12-20");
    expect(a).toEqual({ start: "2026-12-20", end: "" });
    expect(pick(a, "2026-12-24")).toEqual({ start: "2026-12-20", end: "2026-12-24" });
  });
  it("starts over after a full range, and a day before the start becomes the start", () => {
    expect(pick({ start: "2026-12-20", end: "2026-12-24" }, "2026-12-28")).toEqual({ start: "2026-12-28", end: "" });
    expect(pick({ start: "2026-12-20", end: "" }, "2026-12-18")).toEqual({ start: "2026-12-18", end: "" });
  });
  it("allows a one-day trip by tapping the same day twice", () => {
    expect(pick({ start: "2026-12-20", end: "" }, "2026-12-20")).toEqual({ start: "2026-12-20", end: "2026-12-20" });
  });
});

describe("calendar", () => {
  it("lays out December 2026 from Tuesday the 1st, Sunday first", () => {
    const g = monthGrid(2026, 11);
    expect(g[0]).toEqual(["", "", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"]);
    expect(g.flat().filter(Boolean)).toHaveLength(31);
    expect(g.every((w) => w.length === 7)).toBe(true);
  });
  it("marks the start, end and days between, also while hovering the end", () => {
    const r = { start: "2026-12-20", end: "2026-12-22" };
    expect(["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"].map((d) => dayState(r, d))).toEqual(["start", "between", "end", ""]);
    expect(dayState({ start: "2026-12-20", end: "" }, "2026-12-21", "2026-12-23")).toBe("between");
    expect(dayState({ start: "2026-12-20", end: "" }, "2026-12-20")).toBe("single");
  });
  it("moves between months across the year", () => {
    expect([addMonth("2026-12", 1), addMonth("2027-01", -1)]).toEqual(["2027-01", "2026-12"]);
  });
});
