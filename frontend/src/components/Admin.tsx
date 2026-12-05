import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { FEEDBACK_LABELS } from "../types";
import type { AdminOverview, AdminUser, FeedbackItem } from "../types";

const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });

const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "-";

const FEATURE_LABELS: [keyof AdminOverview["feature_usage"], string][] = [
  ["login", "Logins"],
  ["application_created", "Applications added"],
  ["application_moved", "Cards moved"],
  ["tips_used", "AI resume tips"],
  ["email_analyzed", "Emails analyzed"],
  ["resume_tailored", "Resumes tailored"],
  ["cover_letter", "Cover letters"],
];

export default function Admin() {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [feedback, setFeedback] = useState<FeedbackItem[]>([]);
  const [showHandled, setShowHandled] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [o, u, f] = await Promise.all([api.adminOverview(), api.adminUsers(), api.adminFeedback()]);
      setOverview(o);
      setUsers(u);
      setFeedback(f);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load usage data");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function toggleHandled(item: FeedbackItem) {
    try {
      await api.adminFeedbackHandled(item.id, !item.handled);
      setFeedback((list) => list.map((x) => (x.id === item.id ? { ...x, handled: !x.handled } : x)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the feedback");
    }
  }

  if (error) return <p className="error">{error}</p>;
  if (!overview) return <p className="muted">Loading...</p>;

  const maxSignups = Math.max(1, ...overview.signups_per_week.map((w) => w.count));
  const maxActive = Math.max(1, ...overview.daily_activity.map((d) => d.active_users));
  const maxFeature = Math.max(1, ...FEATURE_LABELS.map(([key]) => overview.feature_usage[key]));

  return (
    <div className="dashboard">
      <div className="admin-head">
        <p className="muted">
          Usage numbers and the feedback users choose to send. Notes, job descriptions and resumes are never shown here. Dates are in UTC for the charts.
        </p>
        <button type="button" onClick={() => void load()}>
          Refresh
        </button>
      </div>

      <div className="tiles six">
        <div className="tile">
          <span className="tile-value">{overview.total_users}</span>
          <span className="tile-label">Total users</span>
        </div>
        <div className="tile">
          <span className="tile-value">{overview.new_users_7d}</span>
          <span className="tile-label">New in 7 days ({overview.new_users_30d} in 30)</span>
        </div>
        <div className="tile">
          <span className="tile-value">{overview.active_today}</span>
          <span className="tile-label">Active today</span>
        </div>
        <div className="tile">
          <span className="tile-value">{overview.active_7d}</span>
          <span className="tile-label">Active, last 7 days</span>
        </div>
        <div className="tile">
          <span className="tile-value">{overview.active_30d}</span>
          <span className="tile-label">Active, last 30 days</span>
        </div>
        <div className="tile">
          <span className="tile-value">{overview.total_applications}</span>
          <span className="tile-label">Applications tracked</span>
        </div>
      </div>

      <div className="panels">
        <section className="panel">
          <h3>New users per week</h3>
          <div className="weeks" role="img" aria-label="Bar chart of new users in each of the last 8 weeks">
            {overview.signups_per_week.map((w) => (
              <div className="week" key={w.week_start}>
                <span className="week-count">{w.count}</span>
                <div className="week-bar" style={{ height: `${(w.count / maxSignups) * 100}%` }} />
                <span className="week-label">{dayLabel(w.week_start)}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <h3>Active users per day</h3>
          <div className="weeks days" role="img" aria-label="Bar chart of active users on each of the last 14 days">
            {overview.daily_activity.map((d) => (
              <div className="week" key={d.date} title={`${d.logins} logins`}>
                <span className="week-count">{d.active_users}</span>
                <div className="week-bar" style={{ height: `${(d.active_users / maxActive) * 100}%` }} />
                <span className="week-label">{new Date(`${d.date}T00:00:00`).getDate()}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel wide">
          <h3>What people use (all time)</h3>
          {FEATURE_LABELS.map(([key, label]) => (
            <div className="bar-row wide-label" key={key}>
              <span className="bar-label">{label}</span>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${(overview.feature_usage[key] / maxFeature) * 100}%` }} />
              </div>
              <span className="bar-value">{overview.feature_usage[key]}</span>
            </div>
          ))}
        </section>

        <section className="panel wide">
          <div className="admin-head">
            <h3>
              Feedback ({feedback.filter((f) => !f.handled).length} new, {feedback.length} total)
            </h3>
            <label className="inline-check">
              <input type="checkbox" checked={showHandled} onChange={(e) => setShowHandled(e.target.checked)} /> Show done
            </label>
          </div>
          {feedback.filter((f) => showHandled || !f.handled).length === 0 ? (
            <p className="muted">No {showHandled ? "" : "new "}feedback yet.</p>
          ) : (
            <ul className="feedback-list">
              {feedback
                .filter((f) => showHandled || !f.handled)
                .map((f) => (
                  <li key={f.id} className={f.handled ? "feedback-item done" : "feedback-item"}>
                    <div className="feedback-meta">
                      <span className={`badge ${f.category === "bug" ? "overdue" : "upcoming"}`}>{FEEDBACK_LABELS[f.category]}</span>
                      {f.rating !== null && (
                        <span aria-label={`${f.rating} out of 5`}>
                          {"★".repeat(f.rating)}
                          {"☆".repeat(5 - f.rating)}
                        </span>
                      )}
                      <span className="muted">
                        {f.name ?? "Deleted user"}
                        {f.email ? ` (${f.email})` : ""} · {dateTime(f.created_at)}
                      </span>
                    </div>
                    <p className="feedback-text">{f.message}</p>
                    <button type="button" onClick={() => void toggleHandled(f)}>
                      {f.handled ? "Mark as new" : "Mark as done"}
                    </button>
                  </li>
                ))}
            </ul>
          )}
        </section>

        <section className="panel wide">
          <h3>Users</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Joined</th>
                  <th>Last active</th>
                  <th className="num">Applications</th>
                  <th className="num">Logins</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>
                      {u.name}
                      {u.is_admin && <span className="badge upcoming admin-badge">admin</span>}
                    </td>
                    <td>{u.email}</td>
                    <td>{dateTime(u.joined)}</td>
                    <td>{dateTime(u.last_active)}</td>
                    <td className="num">{u.applications}</td>
                    <td className="num">{u.logins}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}