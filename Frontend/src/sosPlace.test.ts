import { describe, expect, it } from "vitest";
import { clampTop, readPlace, snap } from "./sosPlace";

describe("movable SOS button", () => {
  it("snaps to the nearer side and keeps its height as a share of the screen", () => {
    expect(snap(40, 400, 56, 375, 800)).toEqual({ side: "left", y: 0.5 });
    expect(snap(300, 400, 56, 375, 800)).toEqual({ side: "right", y: 0.5 });
  });
  it("never leaves the screen or covers the top bar and tab bar", () => {
    expect(clampTop(-50, 56, 800)).toBe(68);
    expect(clampTop(5000, 56, 800)).toBe(800 - 56 - 12 - 64);
  });
  it("ignores a missing or broken saved place", () => {
    expect(readPlace(null)).toBeNull();
    expect(readPlace("{bad")).toBeNull();
    expect(readPlace('{"side":"up","y":0.5}')).toBeNull();
    expect(readPlace('{"side":"left","y":0.3}')).toEqual({ side: "left", y: 0.3 });
  });
});
