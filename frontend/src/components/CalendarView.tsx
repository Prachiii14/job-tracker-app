import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { Application, CalendarEvent } from "../types";

interface Props {
  apps: Application[];
  onOpen: (app: Application) => void;
}

const DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const pad = (n: number) => String(n).padStart(2, "0");
const iso = (y: number, m: number, d: number) => `${y}-${pad(m + 1)}-${pad(d)}`;

export default function CalendarView({ apps, onOpen }: Props) {
  const today = new Date();
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth());
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .calendar()
      .then((e) => !cancelled && setEvents(e))
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : "Could not load the calendar"));
    return () => {
      cancelled = true;
    };
  }, [apps]);

  const byDate = useMemo(() => {
    const m = new Map<string, CalendarEvent[]>();
    for (const e of events) m.set(e.date, [...(m.get(e.date) ?? []), e]);
    return m;
  }, [events]);

  const first = new Date(year, month, 1);
  const lead = (first.getDay() + 6) % 7; // Monday first
  const days = new Date(year, month + 1, 0).getDate();
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  while (cells.length % 7 !== 0) cells.push(null);
  const todayIso = iso(today.getFullYear(), today.getMonth(), today.getDate());

  function shift(delta: number) {
    const d = new Date(year, month + delta, 1);
    setYear(d.getFullYear());
    setMonth(d.getMonth());
  }

  function open(id: number) {
    const a = apps.find((x) => x.id === id);
    if (a) onOpen(a);
  }

  return (
    <div>
      <div className="calendar-head">
        <button type="button" onClick={() => shift(-1)} aria-label="Previous month">
          &lsaquo;
        </button>
        <h2>{first.toLocaleDateString(undefined, { month: "long", year: "numeric" })}</h2>
        <button type="button" onClick={() => shift(1)} aria-label="Next month">
          &rsaquo;
        </button>
        <button
          type="button"
          onClick={() => {
            setYear(today.getFullYear());
            setMonth(today.getMonth());
          }}
        >
          Today
        </button>
        <span className="spacer" />
        <button type="button" onClick={() => void api.exportIcs().catch((e) => setError(e instanceof Error ? e.message : "Download failed"))}>
          Export .ics
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="calendar-grid">
        {DOW.map((d) => (
          <div key={d} className="calendar-dow">
            {d}
          </div>
        ))}
        {cells.map((day, i) => {
          if (day === null) return <div key={`e${i}`} className="calendar-cell empty" />;
          const key = iso(year, month, day);
          return (
            <div key={key} className={`calendar-cell${key === todayIso ? " today" : ""}`}>
              <span className="calendar-day">{day}</span>
              {(byDate.get(key) ?? []).map((e, j) => (
                <button
                  key={j}
                  type="button"
                  className={`event ${e.kind}`}
                  title={`${e.title}: ${e.detail}`}
                  onClick={() => open(e.application_id)}
                >
                  {e.title}
                </button>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}