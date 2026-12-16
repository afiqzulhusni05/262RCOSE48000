import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { dateRange } from "./dates";
import { addMonth, dayState, monthGrid, pick, type Range } from "./rangePick";
import CalendarIcon from "./CalendarIcon";

/**
 * One field for a trip's dates. Tapping it opens a calendar: the first tap on a day is the start date, the
 * second the end date (days between are highlighted), then it closes. Two months side by side on wide
 * screens, one on phones. Escape or a tap outside closes it; the arrow keys move between days.
 */
export default function DateRangePicker({ start, end, min, onChange, label }: {
  start: string; end: string; min: string; label: string;
  onChange: (start: string, end: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const [open, setOpen] = useState(false);
  const [range, setRange] = useState<Range>({ start, end });
  const [hover, setHover] = useState("");
  const [month, setMonth] = useState((start || min).slice(0, 7)); // first month shown, "YYYY-MM"
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLButtonElement>(null);

  useEffect(() => { if (!open) setRange({ start, end }); }, [start, end, open]);

  // close on a tap outside
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const show = () => {
    setRange({ start, end });
    setMonth((start || min).slice(0, 7));
    setOpen(true);
    // focus the start day (or the first day that can be chosen) for keyboard users
    requestAnimationFrame(() => box.current?.querySelector<HTMLButtonElement>(`[data-day="${start || min}"]`)?.focus());
  };

  const choose = (day: string) => {
    const next = pick(range, day);
    setRange(next);
    if (next.end) {
      onChange(next.start, next.end);
      setOpen(false);
      field.current?.focus();
    } else {
      onChange(next.start, "");
    }
  };

  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") { setOpen(false); field.current?.focus(); return; }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
    const from = (document.activeElement as HTMLElement | null)?.dataset.day;
    if (!step || !from) return;
    e.preventDefault();
    const d = new Date(`${from}T00:00`);
    d.setDate(d.getDate() + step);
    const to = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    if (to < min) return;
    const shown = [month, addMonth(month, 1)];
    if (!shown.includes(to.slice(0, 7))) setMonth(to.slice(0, 7) < month ? addMonth(month, -1) : addMonth(month, 1));
    requestAnimationFrame(() => box.current?.querySelector<HTMLButtonElement>(`[data-day="${to}"]`)?.focus());
  };

  const weekdays = Array.from({ length: 7 }, (_, i) =>
    new Date(2026, 10, 1 + i).toLocaleDateString(lang, { weekday: "narrow" })); // 1 Nov 2026 is a Sunday
  const title = (ym: string) => new Date(`${ym}-01T00:00`).toLocaleDateString(lang, { month: "long", year: "numeric" });
  const fullDay = (d: string) => new Date(`${d}T00:00`).toLocaleDateString(lang, { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  const renderMonth = (ym: string, second = false) => {
    const [y, m] = ym.split("-").map(Number);
    return (
      <div key={ym} className={"rp-month" + (second ? " rp-second" : "")}>
        <h3 className="rp-title">{title(ym)}</h3>
        <table role="grid" aria-label={title(ym)}>
          <thead><tr>{weekdays.map((w, i) => <th key={i} scope="col" aria-hidden="true">{w}</th>)}</tr></thead>
          <tbody>
            {monthGrid(y, m - 1).map((week, w) => (
              <tr key={w}>
                {week.map((day, i) => {
                  if (!day) return <td key={i} />;
                  const state = dayState(range, day, hover);
                  const past = day < min;
                  return (
                    <td key={i} className={state ? `rp-${state}` : undefined}>
                      <button type="button" data-day={day} disabled={past}
                        tabIndex={day === (range.start || min) ? 0 : -1}
                        aria-pressed={state === "start" || state === "end" || state === "single"}
                        aria-label={fullDay(day)}
                        onClick={() => choose(day)}
                        onPointerEnter={() => setHover(day)}>
                        {Number(day.slice(8))}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <div className="rangepick" ref={box}>
      <span className="rp-label" id="rp-label">{label}</span>
      <button type="button" ref={field} className={"rp-field" + (start ? "" : " empty")} aria-haspopup="dialog" aria-expanded={open}
        aria-labelledby="rp-label rp-value" onClick={() => (open ? setOpen(false) : show())}>
        <CalendarIcon />
        <span id="rp-value">
          {start && end ? dateRange(lang, start, end) : start ? `${dateRange(lang, start, start)} – …` : t("range.placeholder")}
        </span>
      </button>
      {open && (
        <div className="rp-pop" role="dialog" aria-label={label} onKeyDown={onKey} onPointerLeave={() => setHover("")}>
          <p className="rp-hint" role="status">{t(range.start && !range.end ? "range.pickEnd" : "range.pickStart")}</p>
          <div className="rp-nav">
            <button type="button" className="ghost iconbtn" aria-label={t("range.prev")} disabled={month <= min.slice(0, 7)}
              onClick={() => setMonth(addMonth(month, -1))}>‹</button>
            <button type="button" className="ghost iconbtn" aria-label={t("range.next")} onClick={() => setMonth(addMonth(month, 1))}>›</button>
          </div>
          <div className="rp-months">
            {renderMonth(month)}
            {renderMonth(addMonth(month, 1), true)}
          </div>
        </div>
      )}
    </div>
  );
}
