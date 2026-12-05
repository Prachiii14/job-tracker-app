import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { STATUSES, STATUS_LABELS } from "../types";
import type { Application, ApplicationInput, Status, Tailoring } from "../types";
import ContactsSection from "./ContactsSection";
import CoverLetterSection from "./CoverLetterSection";
import ResumePicker from "./ResumePicker";
import RoundsSection from "./RoundsSection";

const RESUME_KEY = "jt_resume_text";

function loadResume(): string {
  try {
    return localStorage.getItem(RESUME_KEY) ?? "";
  } catch {
    return "";
  }
}

function saveResume(text: string): void {
  try {
    localStorage.setItem(RESUME_KEY, text);
  } catch {
    /* only a convenience, ignore */
  }
}

const orNull = (value: string): string | null => (value.trim() === "" ? null : value.trim());

interface Props {
  application: Application | null; // null means "create a new one"
  initialStatus: Status;
  onClose: () => void;
  onChanged: () => Promise<void>;
}

export default function ApplicationModal({ application, initialStatus, onClose, onChanged }: Props) {
  const editing = application !== null;
  const [company, setCompany] = useState(application?.company ?? "");
  const [role, setRole] = useState(application?.role ?? "");
  const [status, setStatus] = useState<Status>(application?.status ?? initialStatus);
  const [location, setLocation] = useState(application?.location ?? "");
  const [jobUrl, setJobUrl] = useState(application?.job_url ?? "");
  const [salary, setSalary] = useState(application?.salary ?? "");
  const [appliedDate, setAppliedDate] = useState(application?.applied_date ?? "");
  const [reminderDate, setReminderDate] = useState(application?.reminder_date ?? "");
  const [reminderNote, setReminderNote] = useState(application?.reminder_note ?? "");
  const [description, setDescription] = useState(application?.job_description ?? "");
  const [notes, setNotes] = useState(application?.notes ?? "");

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const [resume, setResume] = useState(loadResume);
  const [tips, setTips] = useState("");
  const [tipsError, setTipsError] = useState("");
  const [tipsBusy, setTipsBusy] = useState(false);

  const [tailoring, setTailoring] = useState<Tailoring | null>(null);
  const [tailorError, setTailorError] = useState("");
  const [tailorBusy, setTailorBusy] = useState(false);

  const applicationId = application?.id;
  useEffect(() => {
    if (applicationId === undefined) return;
    let cancelled = false;
    api
      .getTailored(applicationId)
      .then((t) => {
        if (!cancelled) setTailoring(t);
      })
      .catch(() => {
        /* 404 just means nothing was saved yet */
      });
    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  async function tailor() {
    if (!application) return;
    setTailorError("");
    setTailorBusy(true);
    saveResume(resume);
    try {
      setTailoring(await api.tailorResume(application.id, resume));
    } catch (err) {
      setTailorError(err instanceof Error ? err.message : "Could not tailor the resume");
    } finally {
      setTailorBusy(false);
    }
  }

  function copy(text: string) {
    void navigator.clipboard?.writeText(text).catch(() => {
      /* clipboard can be blocked; the text is selectable anyway */
    });
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    const payload: ApplicationInput = {
      company: company.trim(),
      role: role.trim(),
      location: orNull(location),
      job_url: orNull(jobUrl),
      salary: orNull(salary),
      job_description: orNull(description),
      notes: orNull(notes),
      applied_date: appliedDate || null,
      reminder_date: reminderDate || null,
      reminder_note: orNull(reminderNote),
    };
    try {
      if (application) await api.update(application.id, payload);
      else await api.create({ ...payload, status });
      await onChanged();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!application || !window.confirm(`Delete ${application.company} - ${application.role}?`)) return;
    setBusy(true);
    try {
      await api.remove(application.id);
      await onChanged();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete");
      setBusy(false);
    }
  }

  async function getTips() {
    if (!application) return;
    setTips("");
    setTipsError("");
    setTipsBusy(true);
    saveResume(resume);
    try {
      const res = await api.tips(application.id, resume);
      setTips(res.tips);
    } catch (err) {
      setTipsError(err instanceof Error ? err.message : "Could not get tips");
    } finally {
      setTipsBusy(false);
    }
  }

  const savedHasDescription = Boolean(application?.job_description?.trim());

  return (
    <div
      className="backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal" role="dialog" aria-modal="true" aria-label={editing ? "Edit application" : "New application"}>
        <header className="modal-head">
          <h2>{editing ? "Edit application" : "New application"}</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </header>

        <form onSubmit={submit} className="form">
          <div className="grid">
            <label>
              Company *
              <input value={company} onChange={(e) => setCompany(e.target.value)} required maxLength={200} autoFocus />
            </label>
            <label>
              Role *
              <input value={role} onChange={(e) => setRole(e.target.value)} required maxLength={200} />
            </label>
            {!editing && (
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
            )}
            <label>
              Location
              <input value={location} onChange={(e) => setLocation(e.target.value)} maxLength={200} />
            </label>
            <label>
              Salary
              <input value={salary} onChange={(e) => setSalary(e.target.value)} maxLength={100} placeholder="e.g. 6-8 LPA" />
            </label>
            <label>
              Job link
              <input type="url" value={jobUrl} onChange={(e) => setJobUrl(e.target.value)} maxLength={500} placeholder="https://" />
            </label>
            <label>
              Applied on
              <input type="date" value={appliedDate} onChange={(e) => setAppliedDate(e.target.value)} />
            </label>
            <label>
              Remind me on
              <input type="date" value={reminderDate} onChange={(e) => setReminderDate(e.target.value)} />
            </label>
            <label>
              Reminder note
              <input value={reminderNote} onChange={(e) => setReminderNote(e.target.value)} maxLength={300} placeholder="e.g. follow up with HR" />
            </label>
          </div>

          <label>
            Job description
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={5} maxLength={20000} />
          </label>
          <label>
            Notes
            <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={3} maxLength={5000} />
          </label>

          {editing && jobUrl && /^https?:\/\//i.test(jobUrl) && (
            <a href={jobUrl} target="_blank" rel="noopener noreferrer" className="link">
              Open job posting
            </a>
          )}

          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}

          <div className="actions">
            {editing && (
              <button type="button" className="danger" onClick={remove} disabled={busy}>
                Delete
              </button>
            )}
            <span className="spacer" />
            <button type="button" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="primary" disabled={busy}>
              {busy ? "Saving..." : "Save"}
            </button>
          </div>
        </form>

        {application && <CoverLetterSection applicationId={application.id} resume={resume} hasDescription={savedHasDescription} />}
        {application && <RoundsSection applicationId={application.id} />}
        {application && <ContactsSection applicationId={application.id} />}

        {editing && (
          <section className="tips">
            <h3>Resume tips (AI)</h3>
            <p className="muted">
              Paste your resume text. Gemini compares it with the <strong>saved</strong> job description and suggests
              improvements. Save the job description first.
            </p>
            <ResumePicker text={resume} onPick={setResume} />
            <textarea
              value={resume}
              onChange={(e) => setResume(e.target.value)}
              rows={5}
              maxLength={15000}
              placeholder="Paste your resume text here (at least 50 characters)"
              aria-label="Resume text"
            />
            <button
              type="button"
              onClick={getTips}
              disabled={tipsBusy || resume.trim().length < 50 || !savedHasDescription}
            >
              {tipsBusy ? "Thinking..." : "Get tips"}
            </button>
            {!savedHasDescription && <p className="hint">Add and save a job description to enable this.</p>}
            {tipsError && (
              <p className="error" role="alert">
                {tipsError}
              </p>
            )}
            {tips && <div className="tips-output">{tips}</div>}
          </section>
        )}

        {editing && (
          <section className="tips tailor">
            <h3>Tailor my resume to this job (AI)</h3>
            <p className="muted">
              Uses the resume text above. It only rewords what is already in your resume and never adds skills or numbers
              you did not write. Suggestions that cannot be matched to your resume are removed. Check every line is true
              before you use it.
            </p>
            <button type="button" onClick={tailor} disabled={tailorBusy || resume.trim().length < 50 || !savedHasDescription}>
              {tailorBusy ? "Working..." : tailoring ? "Tailor again" : "Tailor my resume"}
            </button>
            {!savedHasDescription && <p className="hint">Add and save a job description to enable this.</p>}
            {resume.trim().length < 50 && <p className="hint">Paste your resume text in the box above first.</p>}
            {tailorError && (
              <p className="error" role="alert">
                {tailorError}
              </p>
            )}
            {tailoring && (
              <div className="tailor-output">
                {tailoring.summary && (
                  <div className="change">
                    <strong>Suggested summary</strong>
                    <p>{tailoring.summary}</p>
                    <button type="button" onClick={() => copy(tailoring.summary)}>
                      Copy
                    </button>
                  </div>
                )}
                {tailoring.changes.map((c, i) => (
                  <div className="change" key={i}>
                    <p className="was">{c.original}</p>
                    <p className="now">{c.suggested}</p>
                    <p className="muted">{c.reason}</p>
                    <button type="button" onClick={() => copy(c.suggested)}>
                      Copy
                    </button>
                  </div>
                ))}
                {tailoring.changes.length === 0 && !tailoring.summary && (
                  <p className="muted">No safe rewording suggestions for this job.</p>
                )}
                {tailoring.emphasize.length > 0 && (
                  <p>
                    <strong>Put these first: </strong>
                    {tailoring.emphasize.join(", ")}
                  </p>
                )}
                {tailoring.missing_keywords.length > 0 && (
                  <p>
                    <strong>In the job post but not in your resume: </strong>
                    {tailoring.missing_keywords.join(", ")}
                    <span className="muted"> (add only the ones you really have)</span>
                  </p>
                )}
                {tailoring.dropped > 0 && (
                  <p className="muted">
                    {tailoring.dropped} suggestion{tailoring.dropped === 1 ? "" : "s"} removed because they were not
                    based on your resume.
                  </p>
                )}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}