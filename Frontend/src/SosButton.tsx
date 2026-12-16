import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { getEmergencyCard, getNearbyHospitals, type Hospital } from "./api";
import { useAuth } from "./AuthContext";
import { CardFacts, isEmpty } from "./EmergencyCard";
import type { EmergencyCard } from "./types";
import { clampTop, readPlace, snap, SOS_MARGIN, SOS_PLACE_KEY, type SosPlace } from "./sosPlace";

/** Fire this window event to open the SOS dialog from anywhere: window.dispatchEvent(new Event(OPEN_SOS_EVENT)). */
export const OPEN_SOS_EVENT = "accessitour:open-sos";

type State = "idle" | "locating" | "loading" | "done" | "noLocation" | "failed";

/** Red SOS button on every page. The phone numbers always show, even when the hospital list can't load. */
export default function SosButton() {
  const { t } = useTranslation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [state, setState] = useState<State>("idle");
  const [hospitals, setHospitals] = useState<Hospital[]>([]);
  const numbers = t("sos.numbers") as unknown as [string, string][];
  const user = useAuth().user;
  // a signed-in tourist's emergency card, read each time the dialog opens; null = not loaded (or not a tourist)
  const [card, setCard] = useState<EmergencyCard | null>(null);
  const open = () => {
    dialog.current?.showModal();
    if (user?.role === "tourist") getEmergencyCard().then(setCard).catch(() => setCard(null));
  };

  // The assistant opens this dialog when a message sounds like an emergency.
  const openRef = useRef(open);
  openRef.current = open;
  useEffect(() => {
    const onSos = () => openRef.current();
    window.addEventListener(OPEN_SOS_EVENT, onSos);
    return () => window.removeEventListener(OPEN_SOS_EVENT, onSos);
  }, []);

  const findHospitals = () => {
    if (!navigator.geolocation) return setState("noLocation");
    setState("locating");
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        setState("loading");
        try {
          const found = await getNearbyHospitals(coords.latitude, coords.longitude);
          setHospitals(found.hospitals);
          setState("done");
        } catch {
          setState("failed");
        }
      },
      () => setState("noLocation"),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  };

  const busy = state === "locating" || state === "loading";

  // Movable: press and drag to move it out of the way (it snaps to the nearest side); a tap still opens SOS.
  const [place, setPlace] = useState<SosPlace | null>(() => {
    try { return readPlace(localStorage.getItem(SOS_PLACE_KEY)); } catch { return null; }
  });
  const [dragAt, setDragAt] = useState<{ x: number; y: number } | null>(null); // top-left while dragging
  const moved = useRef(false);
  const [, setViewport] = useState(0);
  useEffect(() => { // keep it on screen when the window changes size or the phone turns
    const re = () => setViewport((n) => n + 1);
    window.addEventListener("resize", re);
    return () => window.removeEventListener("resize", re);
  }, []);

  const onPointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    const btn = e.currentTarget;
    const r = btn.getBoundingClientRect();
    const dx = e.clientX - r.left, dy = e.clientY - r.top, sx = e.clientX, sy = e.clientY;
    moved.current = false;
    const move = (ev: PointerEvent) => {
      if (!moved.current && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 8) return;
      moved.current = true;
      const x = Math.min(Math.max(ev.clientX - dx, 0), innerWidth - r.width);
      const y = Math.min(Math.max(ev.clientY - dy, 0), innerHeight - r.height);
      setDragAt({ x, y });
    };
    const up = (ev: PointerEvent) => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      setDragAt(null);
      if (!moved.current) return;
      const next = snap(ev.clientX - dx, ev.clientY - dy, r.width, innerWidth, innerHeight);
      setPlace(next);
      try { localStorage.setItem(SOS_PLACE_KEY, JSON.stringify(next)); } catch { /* not saved: fine */ }
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };
  const onClick = () => {
    if (moved.current) { moved.current = false; return; } // the end of a drag, not a tap
    open();
  };

  const size = 64;
  const style: React.CSSProperties | undefined = dragAt
    ? { left: dragAt.x, top: dragAt.y, right: "auto", bottom: "auto", transition: "none" }
    : place
      ? { top: clampTop(place.y * innerHeight, size, innerHeight), bottom: "auto",
          ...(place.side === "left" ? { left: SOS_MARGIN, right: "auto" } : { right: SOS_MARGIN, left: "auto" }) }
      : undefined;

  return (
    <>
      <button type="button" className={"sos-fab" + (dragAt ? " dragging" : "")} style={style}
        onPointerDown={onPointerDown} onClick={onClick} aria-label={t("sos.open")} title={t("sos.moveHint")}>
        {t("sos.button")}
      </button>
      <dialog ref={dialog} className="sos-dialog" aria-labelledby="sos-title">
        <header>
          <h2 id="sos-title">{t("sos.title")}</h2>
          <button type="button" className="ghost small" onClick={() => dialog.current?.close()}>{t("sos.close")}</button>
        </header>
        <p className="muted">{t("sos.intro")}</p>
        <ul className="sos-numbers">
          {numbers.map(([num, what]) => (
            <li key={num}>
              <a href={`tel:${num}`} className={num === "119" ? "urgent" : ""}>
                <strong>{num}</strong><span>{what}</span>
              </a>
            </li>
          ))}
        </ul>

        {user?.role === "tourist" && card && (
          <section className="sos-card" aria-labelledby="sos-card-title">
            <h3 id="sos-card-title">{t("card.title")}</h3>
            {isEmpty(card)
              ? <p className="muted">{t("card.sosEmpty")} <Link to="/profile" onClick={() => dialog.current?.close()}>{t("card.sosAdd")}</Link></p>
              : <><p className="muted">{t("card.sosShow")}</p><CardFacts card={card} /></>}
          </section>
        )}

        <h3>{t("sos.hospitalsTitle")}</h3>
        {state !== "done" && (
          <button type="button" className="primary" onClick={findHospitals} disabled={busy}>
            {busy ? t("sos.finding") : t("sos.find")}
          </button>
        )}
        <p role="status" className="muted">{busy ? t("sos.finding") : ""}</p>
        {state === "noLocation" && <p role="alert" className="error">{t("sos.noLocation")}</p>}
        {state === "failed" && <p role="alert" className="error">{t("sos.failed")}</p>}
        {state === "done" && hospitals.length === 0 && <p>{t("sos.none")}</p>}
        {state === "done" && hospitals.length > 0 && (
          <ul className="sos-hospitals">
            {hospitals.map((h) => (
              <li key={h.hpid ?? h.name}>
                <div>
                  <strong>{h.name}</strong>
                  <small>
                    {[h.kind, h.distance_m != null ? t("sos.away", { km: (h.distance_m / 1000).toFixed(1) }) : null].filter(Boolean).join(" · ")}
                  </small>
                  {h.address && <small>{h.address}</small>}
                </div>
                <div className="rowbtns">
                  {h.phone && <a className="btn small" href={`tel:${h.phone}`}>{t("sos.call", { phone: h.phone })}</a>}
                  <a className="btn small" target="_blank" rel="noreferrer"
                    href={`https://map.kakao.com/link/to/${encodeURIComponent(h.name)},${h.latitude},${h.longitude}`}>
                    {t("sos.directions")}
                  </a>
                </div>
              </li>
            ))}
          </ul>
        )}
      </dialog>
    </>
  );
}
