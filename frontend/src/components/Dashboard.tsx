import { useEffect, useState } from "react";
import { api } from "../api";
import { STATUSES, STATUS_LABELS } from "../types";
import type { Stats } from "../types";

const pct = (value: number | null) => (value === null ? "-" : `${value}%`);

function weekLabel(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export default function Dashboard({ refreshKey }: { refreshKey: unknown }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .stats()
      .then((s) => {
        if (!cancelled) setStats(s);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load stats");
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  if (error) return <p className="error">{error}</p>;
  if (!stats) return <p className="muted">Loading...</p>;
  if (stats.total === 0) return <p className="muted">Add your first application on the Board to see your stats here.</p>;

  const maxWeek = Math.max(1, ...stats.weekly_applications.map((w) => w.count));
  const funnelMax = Math.max(1, stats.funnel.applied);
  const funnel: [string, number][] = [
    ["Applied", stats.funnel.applied],
    ["Interview", stats.funnel.interview],
    ["Offer", stats.funnel.offer],
  ];

  return (
    <div className="dashboard">
      <div className="tiles">
        <div className="tile">
          <span className="tile-value">{stats.total}</span>
          <span className="tile-label">Total applications</span>
        </div>
        <div className="tile">
          <span className="tile-value">{stats.active}</span>
          <span className="tile-label">Active (applied + interview)</span>
        </div>
        <div className="tile">
          <span className="tile-value">{pct(stats.interview_rate)}</span>
          <span className="tile-label">Interview rate</span>
        </div>
        <div className="tile">
          <span className="tile-value">{pct(stats.offer_rate)}</span>
          <span className="tile-label">Offer rate</span>
        </div>
      </div>

      <div className="panels">
        <section className="panel">
          <h3>Funnel</h3>
          <p className="muted">Applications that ever reached each stage.</p>
          {funnel.map(([label, value]) => (
            <div className="bar-row" key={label}>
              <span className="bar-label">{label}</span>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${(value / funnelMax) * 100}%` }} />
              </div>
              <span className="bar-value">{value}</span>
            </div>
          ))}
        </section>

        <section className="panel">
          <h3>By status</h3>
          {STATUSES.map((s) => (
            <div className="bar-row" key={s}>
              <span className="bar-label">{STATUS_LABELS[s]}</span>
              <div className="bar-track">
                <div className="bar-fill alt" style={{ width: `${(stats.by_status[s] / stats.total) * 100}%` }} />
              </div>
              <span className="bar-value">{stats.by_status[s]}</span>
            </div>
          ))}
        </section>

        <section className="panel wide">
          <h3>Applications per week</h3>
          <div className="weeks" role="img" aria-label="Bar chart of applications sent in each of the last 8 weeks">
            {stats.weekly_applications.map((w) => (
              <div className="week" key={w.week_start}>
                <span className="week-count">{w.count}</span>
                <div className="week-bar" style={{ height: `${(w.count / maxWeek) * 100}%` }} />
                <span className="week-label">{weekLabel(w.week_start)}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
