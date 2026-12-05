import { useEffect, useState } from "react";
import { api } from "../api";
import { EMAIL_TYPE_LABELS, STATUSES, STATUS_LABELS } from "../types";
import type { Application, ApplicationInput, EmailAnalysis, EmailType, Status } from "../types";

const TYPE_TO_STATUS: Record<EmailType, Status> = {
  application_received: "applied",
  assessment: "interview",
  interview: "interview",
  offer: "offer",
  rejection: "rejected",
  other: "applied",
};

const LEVEL_TITLES = {
  looks_ok: "No warning signs found",
  suspicious: "Be careful: some warning signs",
  likely_scam: "Many warning signs: likely a scam",
} as const;

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

interface Props {
  apps: Application[];
  onClose: () => void;
  onChanged: () => Promise<void>;
}

export default function EmailAnalyzer({ apps, onClose, onChanged }: Props) {
  const [text, setText] = useState("");
  const [sender, setSender] = useState("");
  const [result, setResult] = useState<EmailAnalysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState<Status>("applied");
  const [reminderDate, setReminderDate] = useState("");
  const [reminderNote, setReminderNote] = useState("");
  const [verified, setVerified] = useState(false);
  const [saved, setSaved] = useState("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function analyze() {
    setError("");
    setSaved("");
    setResult(null);
    setVerified(false);
    setBusy(true);
    try {
      const r = await api.analyzeEmail(text, sender);
      setResult(r);
      setCompany(r.company ?? "");
      setRole(r.role ?? "");
      setStatus(TYPE_TO_STATUS[r.type]);
      setReminderDate(r.deadline ?? "");
      setReminderNote(r.deadline_note ?? (r.type === "assessment" ? "Finish the assessment" : ""));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze the email");
    } finally {
      setBusy(false);
    }
  }

  const existing = company.trim()
    ? apps.find((a) => same(a.company, company) && (!role.trim() || same(a.role, role))) ??
      apps.find((a) => same(a.company, company))
    : undefined;
  const risky = result?.scam.level === "likely_scam";
  const needsConfirm = risky && !verified;

  async function save() {
    if (!result) return;
    setError("");
    setBusy(true);
    try {
      const reminder = {
        reminder_date: reminderDate || null,
        reminder_note: reminderNote.trim() || null,
      };
      if (existing) {
        // keep what is already on the card; only change status and the reminder
        await api.update(existing.id, { ...reminder });
        if (existing.status !== status) await api.move(existing.id, status, 0);
        setSaved(`Updated the ${existing.company} card.`);
      } else {
        const payload: ApplicationInput = {
          company: company.trim(),
          role: role.trim() || "Not specified",
          status,
          location: null,
          job_url: null,
          salary: null,
          job_description: null,
          notes: result.summary ? `From email: ${result.summary}` : null,
          applied_date: null,
          ...reminder,
        };
        await api.create(payload);
        setSaved(`Added ${payload.company} to your board.`);
      }
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal" role="dialog" aria-modal="true" aria-label="Analyze an email">
        <header className="modal-head">
          <h2>Analyze an email</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </header>

        <p className="muted">
          Paste a job email. The text is sent to Gemini to find the company, role and deadline. Nothing is read from your
          inbox, and the email text is not stored.
        </p>
        <div className="form">
          <label>
            Sender (optional, filled from the "From:" line if you paste it)
            <input value={sender} onChange={(e) => setSender(e.target.value)} maxLength={320} placeholder="hr@company.com" />
          </label>
          <label>
            Email text
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={7}
              maxLength={20000}
              placeholder="Paste the whole email here (at least 30 characters)"
            />
          </label>
          <div className="actions">
            <span className="spacer" />
            <button type="button" className="primary" onClick={analyze} disabled={busy || text.trim().length < 30}>
              {busy && !result ? "Analyzing..." : "Analyze"}
            </button>
          </div>
        </div>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        {result && (
          <section className="analysis" aria-label="Analysis result">
            <div className={`risk ${result.scam.level}`} role="status">
              <strong>{LEVEL_TITLES[result.scam.level]}</strong>
              <p>{result.scam.advice}</p>
              {result.scam.reasons.length > 0 && (
                <ul>
                  {result.scam.reasons.map((r) => (
                    <li key={r.code}>{r.text}</li>
                  ))}
                </ul>
              )}
              {result.scam.positives.length > 0 && (
                <ul className="good">
                  {result.scam.positives.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              )}
              {result.scam.notes.map((n) => (
                <p key={n} className="muted">
                  {n}
                </p>
              ))}
              <p className="muted">
                This is a risk estimate, not proof. Check the company on its official website before you share any
                details or pay anything.
              </p>
            </div>

            <h3>
              {EMAIL_TYPE_LABELS[result.type]}
              {result.sender && <span className="muted"> · from {result.sender}</span>}
            </h3>
            {result.summary && <p>{result.summary}</p>}

            <div className="grid">
              <label>
                Company
                <input value={company} onChange={(e) => setCompany(e.target.value)} maxLength={200} />
              </label>
              <label>
                Role
                <input value={role} onChange={(e) => setRole(e.target.value)} maxLength={200} />
              </label>
              <label>
                Column
                <select value={status} onChange={(e) => setStatus(e.target.value as Status)}>
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {STATUS_LABELS[s]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Remind me on
                <input type="date" value={reminderDate} onChange={(e) => setReminderDate(e.target.value)} />
              </label>
              <label>
                Reminder note
                <input value={reminderNote} onChange={(e) => setReminderNote(e.target.value)} maxLength={300} />
              </label>
            </div>
            {result.deadline === null && <p className="hint">No deadline was found in the email. Set a date yourself if needed.</p>}

            {risky && (
              <label className="check">
                <input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} />I have checked that
                this company and email are genuine
              </label>
            )}

            {saved ? (
              <p className="success" role="status">
                {saved}
              </p>
            ) : (
              <div className="actions">
                <span className="spacer" />
                <button type="button" className="primary" onClick={save} disabled={busy || !company.trim() || needsConfirm}>
                  {existing ? `Update existing card (${existing.company})` : "Add to board"}
                </button>
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
