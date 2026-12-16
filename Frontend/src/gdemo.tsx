// Temporary local demo with made-up data. Not committed; delete when done.
const guide = { id: 5, full_name: "Mina Seo", photo_url: null, gender: "FEMALE", languages: ["en", "ko"], regions: ["SEOUL", "BUSAN"],
  attributes: ["FOOD"], accessibility_experience: ["WHEELCHAIR"], verified: true, rating_average: 4.8, rating_count: 12 };
const seg = (id: number, region: string, s: string, e: string, position: number) => ({ id, region, service_type: "FULL_DAY", start_date: s, end_date: e,
  group_size: 2, attributes: ["FOOD", "HISTORY"], budget: null, start_time: null, end_time: null, position });
const trip = { id: 1, title: "cities:seoul,busan", start_date: "2026-12-20", end_date: "2026-12-24", created_at: "2026-12-16T05:00:00Z",
  segments: [seg(11, "SEOUL", "2026-12-20", "2026-12-22", 0), seg(12, "BUSAN", "2026-12-23", "2026-12-24", 1)] };
const factor = { factor: "language", weight: 1, score: 1, points: 30, reason: "Speaks your language" };
const tourist = { id: 3, full_name: "Aina Rahman", preferred_language: "en", mobility_level: "WHEELCHAIR", photo_url: null };
const trips: any[] = [trip];
const solo: Record<number, any> = {}; // by segment id
const item = (id: number, date: string, st: string, en: string, place: string, act: string, lat: number, lng: number) => ({ id, date, start_time: st,
  end_time: en, place_name: place, activity: act, latitude: lat, longitude: lng, transport: "TRANSIT", meal: null, edited_by: "AI", progress: "UPCOMING", needs_accessibility_check: false });
const STOPS: Record<number, any[]> = {
  11: [item(1, "2026-12-20", "10:00", "12:00", "Gyeongbokgung Palace", "Royal palace. Access check: step-free main path; ramps at most halls.", 37.5796, 126.977),
    item(2, "2026-12-20", "13:00", "14:00", "Tosokchon Samgyetang", "Lunch: ginseng chicken soup. Access check: one small step at the door.", 37.5778, 126.9714),
    item(3, "2026-12-21", "10:00", "12:30", "National Museum of Korea", "Korean history. Access check: lifts and accessible toilets.", 37.5239, 126.9803)],
  12: [item(4, "2026-12-23", "10:00", "12:00", "Haeundae Beach", "Beach walk. Access check: boardwalk and beach mats for wheelchairs.", 35.1587, 129.1604),
    item(5, "2026-12-24", "11:00", "13:00", "Gamcheon Culture Village", "Painted village. Access check: steep lanes; main road only.", 35.0975, 129.0106)],
};
const PLACES = [["City Hall Plaza", 37.5663, 126.9779], ["Local market", 37.57, 126.99], ["City museum", 37.56, 126.97]] as const;
const make = (segId: number) => {
  const s = trips.flatMap((x) => x.segments).find((x: any) => x.id === segId)!;
  const stops = STOPS[segId] ?? PLACES.map(([n, la, ln], k) => item(segId * 10 + k, s.start_date, `${10 + k * 2}:00`, `${11 + k * 2}:00`, n,
    "Suggested by the AI. Access check: step-free entrance (made-up demo data).", la, ln));
  return { id: 40 + segId, booking_id: null, booking_status: null, self_guided: true, segment_id: segId, paid_at: null,
    trip_id: trips.find((x) => x.segments.some((y: any) => y.id === segId)).id, region: s.region,
    start_date: s.start_date, end_date: s.end_date, group_size: 2, tourist, guide: null, you_are: "TOURIST", accessibility_review: false,
    approved_by_tourist: false, approved_by_guide: false, created_at: new Date().toISOString(), comments: [], items: stops };
};
const real = window.fetch.bind(window);
const json = (x: unknown) => new Response(JSON.stringify(x), { status: 200, headers: { "Content-Type": "application/json" } });
window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
  const url = String(input instanceof Request ? input.url : input);
  const m = url.match(/\/api\/v1(\/[^?]*)/);
  if (!m) return real(input, init);
  const p = m[1], method = (init?.method ?? "GET").toUpperCase();
  if (p === "/users/me") return json({ id: 9, email: "demo@example.com", full_name: "Aina Rahman", role: "TOURIST", created_at: "2026-01-01" });
  if (p === "/tourists/me" && method !== "GET") return json({ id: 3, mobility_level: "WHEELCHAIR", preferred_language: "en", languages: ["en"], dietary: [] });
  if (p === "/tourists/me") return json({ id: 3, mobility_level: "WHEELCHAIR", preferred_language: "en", languages: ["en"], dietary: [] });
  if (p === "/trips" && method === "POST") {
    const body = JSON.parse(String(init?.body));
    const id = trips.length + 1;
    const segs = body.segments.map((x: any, k: number) => ({ ...x, id: id * 100 + k, position: k, start_time: x.start_time ?? null, end_time: x.end_time ?? null }));
    const made = { id, title: body.title, start_date: segs[0].start_date, end_date: segs[segs.length - 1].end_date, created_at: new Date().toISOString(), segments: segs };
    trips.push(made);
    return json(made);
  }
  if (p === "/trips") return json(trips);
  const tr = p.match(/^\/trips\/(\d+)(\/matches)?$/);
  if (tr) {
    const x = trips.find((y) => y.id === Number(tr[1]));
    return json(tr[2] ? { trip_id: x.id, segments: x.segments.map((s: any) => ({ segment: s, total: 1, excluded: [],
      items: [{ guide, total_score: 82, estimated_price: 360000, breakdown: [factor] }] })) } : x);
  }
  if (p.includes("connecting-options")) return json({ segment_id: 11, options: [] });
  if (p === "/bookings/me") return json([]);
  if (p === "/itineraries" && method === "GET") return json(Object.values(solo).map((x) => ({ id: x.id, booking_id: null, self_guided: true,
    segment_id: x.segment_id, trip_id: x.trip_id, region: x.region, start_date: x.start_date, end_date: x.end_date, tourist_name: "Aina Rahman",
    guide_name: "", stops: x.items.length, approved_by_tourist: false, approved_by_guide: false })));
  if (p === "/itineraries/self-guided") {
    await new Promise((r) => setTimeout(r, 400));
    const segId = JSON.parse(String(init?.body)).segment_id;
    solo[segId] ??= make(segId);
    return json(solo[segId]);
  }
  const one = p.match(/^\/itineraries\/(\d+)$/);
  if (one) return json(Object.values(solo).find((x) => x.id === Number(one[1])));
  if (p.endsWith("/translate")) return json({ items: {}, names: {} });
  return json([]);
};
localStorage.setItem("accessitour-token", "demo");
history.replaceState(null, "", "/plan");
import("./main");
