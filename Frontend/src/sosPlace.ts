/** Where the movable SOS button sits: snapped to the left or right edge, at a height. Tested in sosPlace.test.ts. */

export interface SosPlace { side: "left" | "right"; y: number } // y: the button's top, as a share (0–1) of the screen height

export const SOS_PLACE_KEY = "accessitour-sos-place";
const MARGIN = 12; // px from the screen's edges

/** After a drag ends at the button's top-left (x, y): the nearest side, and the height kept inside the screen. */
export function snap(x: number, y: number, size: number, width: number, height: number): SosPlace {
  const side = x + size / 2 < width / 2 ? "left" : "right";
  return { side, y: clampTop(y, size, height) / height };
}

/** A top position that keeps the whole button on screen, clear of the edges. */
export function clampTop(top: number, size: number, height: number): number {
  return Math.min(Math.max(top, MARGIN + 56), height - size - MARGIN - 64); // clear of the top bar and the phone tab bar
}

/** The saved place, or null (the button's usual bottom-right spot) when none or unreadable. */
export function readPlace(raw: string | null): SosPlace | null {
  try {
    const p = raw ? JSON.parse(raw) : null;
    return p && (p.side === "left" || p.side === "right") && typeof p.y === "number" && p.y >= 0 && p.y <= 1 ? p : null;
  } catch {
    return null;
  }
}

export { MARGIN as SOS_MARGIN };
