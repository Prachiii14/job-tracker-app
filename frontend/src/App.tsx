import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { useAuth } from "./auth";
import AuthPage from "./components/AuthPage";
import ApplicationModal from "./components/ApplicationModal";
import Board from "./components/Board";
import Admin from "./components/Admin";
import Dashboard from "./components/Dashboard";
import CalendarView from "./components/CalendarView";
import EmailAnalyzer from "./components/EmailAnalyzer";
import FeedbackModal from "./components/FeedbackModal";
import ResetPassword from "./components/ResetPassword";
import ResumeMaker from "./components/ResumeMaker";
import Toolbar from "./components/Toolbar";
import { useTheme } from "./theme";
import { formatDay } from "./components/Card";
import type { Application, Status } from "./types";

type View = "board" | "calendar" | "dashboard" | "resume" | "admin";

interface ModalState {
  application: Application | null;
  status: Status;
}

function Tracker() {
  const { user, logout } = useAuth();
  const [view, setView] = useState<View>("board");
  const [apps, setApps] = useState<Application[]>([]);
  const [reminders, setReminders] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState<ModalState | null>(null);
  const [analyzer, setAnalyzer] = useState(false);
  const [feedback, setFeedback] = useState(false);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<Status | "all">("all");
  const [theme, cycleTheme] = useTheme();

  const needle = query.trim().toLowerCase();
  const filter =
    needle || statusFilter !== "all"
      ? (a: Application) =>
          (statusFilter === "all" || a.status === statusFilter) &&
          (!needle || [a.company, a.role, a.location, a.notes].some((f) => f?.toLowerCase().includes(needle)))
      : undefined;

  const reload = useCallback(async () => {
    try {
      const [a, r] = await Promise.all([api.list(), api.reminders()]);
      setApps(a);
      setReminders(r);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your applications");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  return (
    <div className="shell">
      <header className="topbar">
        <h1>Job Tracker</h1>
        <nav aria-label="Views">
          <button type="button" className={view === "board" ? "tab active" : "tab"} onClick={() => setView("board")}>
            Board
          </button>
          <button type="button" className={view === "calendar" ? "tab active" : "tab"} onClick={() => setView("calendar")}>
            Calendar
          </button>
          <button type="button" className={view === "dashboard" ? "tab active" : "tab"} onClick={() => setView("dashboard")}>
            Dashboard
          </button>
          <button type="button" className={view === "resume" ? "tab active" : "tab"} onClick={() => setView("resume")}>
            Resume
          </button>
          {user?.is_admin && (
            <button type="button" className={view === "admin" ? "tab active" : "tab"} onClick={() => setView("admin")}>
              Admin
            </button>
          )}
        </nav>
        <span className="spacer" />
        <button type="button" onClick={() => setAnalyzer(true)}>
          Analyze email
        </button>
        <button type="button" onClick={() => setFeedback(true)}>
          Feedback
        </button>
        <button type="button" className="primary" onClick={() => setModal({ application: null, status: "wishlist" })}>
          + Add
        </button>
        <button type="button" onClick={cycleTheme} title="Switch between system, light and dark" aria-label={`Theme: ${theme}. Click to change`}>
          Theme: {theme}
        </button>
        <span className="user">{user?.name}</span>
        <button type="button" onClick={logout}>
          Log out
        </button>
      </header>

      {error && (
        <p className="banner error" role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <p className="muted pad">Loading...</p>
      ) : view === "board" ? (
        <main className="content">
          {reminders.length > 0 && (
            <section className="reminders" aria-label="Reminders">
              <h2>Reminders</h2>
              <ul>
                {reminders.map((r) => (
                  <li key={r.id}>
                    <button type="button" className={`reminder ${r.reminder_state ?? ""}`} onClick={() => setModal({ application: r, status: r.status })}>
                      <strong>{r.company}</strong>
                      <span>
                        {r.reminder_note || "Follow up"} · {r.reminder_date ? formatDay(r.reminder_date) : ""}
                        {r.reminder_state === "overdue" ? " (overdue)" : r.reminder_state === "today" ? " (today)" : ""}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Toolbar query={query} onQuery={setQuery} status={statusFilter} onStatus={setStatusFilter} onImported={reload} />
          <Board
            filter={filter}
            apps={apps}
            onOpen={(application) => setModal({ application, status: application.status })}
            onAdd={(status) => setModal({ application: null, status })}
            onReload={reload}
            onError={setError}
          />
        </main>
      ) : view === "calendar" ? (
        <main className="content">
          <CalendarView apps={apps} onOpen={(application) => setModal({ application, status: application.status })} />
        </main>
      ) : view === "resume" ? (
        <main className="content">
          <ResumeMaker />
        </main>
      ) : view === "admin" && user?.is_admin ? (
        <main className="content">
          <Admin />
        </main>
      ) : (
        <main className="content">
          <Dashboard refreshKey={apps} />
        </main>
      )}

      {feedback && <FeedbackModal onClose={() => setFeedback(false)} />}
      {analyzer && <EmailAnalyzer apps={apps} onClose={() => setAnalyzer(false)} onChanged={reload} />}

      {modal && (
        <ApplicationModal
          key={modal.application?.id ?? `new-${modal.status}`}
          application={modal.application}
          initialStatus={modal.status}
          onClose={() => setModal(null)}
          onChanged={reload}
        />
      )}
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();
  const [resetToken, setResetToken] = useState(() => new URLSearchParams(window.location.search).get("reset"));
  if (resetToken) {
    return (
      <ResetPassword
        token={resetToken}
        onDone={() => {
          window.history.replaceState(null, "", window.location.pathname); // drop the token from the address bar
          setResetToken(null);
        }}
      />
    );
  }
  if (loading) return <p className="muted pad">Loading...</p>;
  return user ? <Tracker /> : <AuthPage />;
}