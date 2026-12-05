import { useEffect, useState } from "react";
import { api } from "../api";

interface Job {
  title: string;
  company: string;
  dates: string;
  bullets: string; // one achievement per line
}
interface School {
  degree: string;
  school: string;
  dates: string;
}
interface Data {
  name: string;
  headline: string;
  email: string;
  phone: string;
  location: string;
  links: string; // one link per line
  summary: string;
  jobs: Job[];
  schools: School[];
  skills: string; // comma separated
}

type Template = "classic" | "modern" | "minimal" | "executive" | "compact";

const TEMPLATES: { id: Template; label: string; hint: string }[] = [
  { id: "classic", label: "Classic", hint: "Serif, traditional" },
  { id: "modern", label: "Modern", hint: "Blue accent bar" },
  { id: "minimal", label: "Minimal", hint: "Clean, lots of space" },
  { id: "executive", label: "Executive", hint: "Centered header" },
  { id: "compact", label: "Compact", hint: "Fits more on one page" },
];
const TEMPLATE_KEY = "jt_resume_template";

function loadTemplate(): Template {
  try {
    const t = localStorage.getItem(TEMPLATE_KEY);
    if (TEMPLATES.some((x) => x.id === t)) return t as Template;
  } catch {
    /* ignore */
  }
  return "classic";
}

const KEY = "jt_resume_maker";
const EMPTY_JOB: Job = { title: "", company: "", dates: "", bullets: "" };
const EMPTY_SCHOOL: School = { degree: "", school: "", dates: "" };
const EMPTY: Data = {
  name: "",
  headline: "",
  email: "",
  phone: "",
  location: "",
  links: "",
  summary: "",
  jobs: [{ ...EMPTY_JOB }],
  schools: [{ ...EMPTY_SCHOOL }],
  skills: "",
};

function load(): Data {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return { ...EMPTY, ...(JSON.parse(raw) as Partial<Data>) };
  } catch {
    /* blocked or corrupt storage: start empty */
  }
  return EMPTY;
}

const lines = (s: string) => s.split("\n").map((l) => l.trim()).filter(Boolean);
const skillList = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

/** Plain text version, so the resume can be saved and used by tips, tailoring and cover letters. */
function toText(d: Data): string {
  const out: string[] = [];
  out.push(d.name, d.headline);
  out.push([d.email, d.phone, d.location, ...lines(d.links)].filter(Boolean).join(" | "));
  if (d.summary.trim()) out.push("", "SUMMARY", d.summary.trim());
  const jobs = d.jobs.filter((j) => j.title || j.company);
  if (jobs.length) {
    out.push("", "EXPERIENCE");
    for (const j of jobs) {
      out.push([j.title, j.company].filter(Boolean).join(", ") + (j.dates ? ` (${j.dates})` : ""));
      for (const b of lines(j.bullets)) out.push(`- ${b}`);
    }
  }
  const schools = d.schools.filter((s) => s.degree || s.school);
  if (schools.length) {
    out.push("", "EDUCATION");
    for (const s of schools) out.push([s.degree, s.school].filter(Boolean).join(", ") + (s.dates ? ` (${s.dates})` : ""));
  }
  if (skillList(d.skills).length) out.push("", "SKILLS", skillList(d.skills).join(", "));
  return out.filter((l, i, a) => !(l === "" && a[i - 1] === "")).join("\n").trim();
}

function Preview({ d, template }: { d: Data; template: Template }) {
  const contact = [d.email, d.phone, d.location, ...lines(d.links)].filter(Boolean);
  const jobs = d.jobs.filter((j) => j.title || j.company);
  const schools = d.schools.filter((s) => s.degree || s.school);
  const skills = skillList(d.skills);
  return (
    <div className={`resume-sheet ${template}`}>
      <header>
        <h1>{d.name || "Your Name"}</h1>
        {d.headline && <p className="headline">{d.headline}</p>}
        {contact.length > 0 && <p className="contact">{contact.join("  ·  ")}</p>}
      </header>
      {d.summary.trim() && (
        <section>
          <h2>Summary</h2>
          <p>{d.summary.trim()}</p>
        </section>
      )}
      {jobs.length > 0 && (
        <section>
          <h2>Experience</h2>
          {jobs.map((j, i) => (
            <div key={i} className="entry">
              <div className="entry-head">
                <strong>{[j.title, j.company].filter(Boolean).join(", ")}</strong>
                <span>{j.dates}</span>
              </div>
              {lines(j.bullets).length > 0 && (
                <ul>
                  {lines(j.bullets).map((b, k) => (
                    <li key={k}>{b}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </section>
      )}
      {schools.length > 0 && (
        <section>
          <h2>Education</h2>
          {schools.map((s, i) => (
            <div key={i} className="entry">
              <div className="entry-head">
                <strong>{[s.degree, s.school].filter(Boolean).join(", ")}</strong>
                <span>{s.dates}</span>
              </div>
            </div>
          ))}
        </section>
      )}
      {skills.length > 0 && (
        <section>
          <h2>Skills</h2>
          <p>{skills.join(", ")}</p>
        </section>
      )}
    </div>
  );
}

export default function ResumeMaker() {
  const [d, setD] = useState<Data>(load);
  const [template, setTemplate] = useState<Template>(loadTemplate);
  const [saveName, setSaveName] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(d)); // draft is kept in this browser
    } catch {
      /* ignore */
    }
  }, [d]);

  function pickTemplate(t: Template) {
    setTemplate(t);
    try {
      localStorage.setItem(TEMPLATE_KEY, t);
    } catch {
      /* ignore */
    }
  }

  const set = <K extends keyof Data>(k: K, v: Data[K]) => setD((p) => ({ ...p, [k]: v }));
  const setJob = (i: number, patch: Partial<Job>) =>
    set("jobs", d.jobs.map((j, x) => (x === i ? { ...j, ...patch } : j)));
  const setSchool = (i: number, patch: Partial<School>) =>
    set("schools", d.schools.map((s, x) => (x === i ? { ...s, ...patch } : s)));

  const text = toText(d);

  async function save() {
    setError("");
    setMessage("");
    if (text.length < 50) {
      setError("Fill in a bit more of your resume first (at least 50 characters).");
      return;
    }
    if (text.length > 15000) {
      setError("This resume is too long to save (limit 15,000 characters).");
      return;
    }
    setBusy(true);
    try {
      await api.addResume(saveName.trim() || `${d.name || "My resume"}`, text);
      setMessage("Saved. You can pick it in the resume box when you open an application.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the resume");
    } finally {
      setBusy(false);
    }
  }

  function clearAll() {
    if (window.confirm("Clear everything you typed?")) setD({ ...EMPTY, jobs: [{ ...EMPTY_JOB }], schools: [{ ...EMPTY_SCHOOL }] });
  }

  return (
    <div className="resume-maker">
      <div className="resume-form">
        <div className="admin-head">
          <h2>Resume maker</h2>
          <button type="button" onClick={clearAll}>
            Clear
          </button>
        </div>
        <p className="muted">Your draft is kept in this browser while you type.</p>

        <div className="form">
          <div className="grid">
            <label>
              Full name
              <input value={d.name} onChange={(e) => set("name", e.target.value)} />
            </label>
            <label>
              Headline
              <input value={d.headline} onChange={(e) => set("headline", e.target.value)} placeholder="e.g. Frontend developer" />
            </label>
            <label>
              Email
              <input type="email" value={d.email} onChange={(e) => set("email", e.target.value)} />
            </label>
            <label>
              Phone
              <input value={d.phone} onChange={(e) => set("phone", e.target.value)} />
            </label>
            <label>
              Location
              <input value={d.location} onChange={(e) => set("location", e.target.value)} placeholder="City, State" />
            </label>
            <label>
              Links (one per line)
              <textarea rows={2} value={d.links} onChange={(e) => set("links", e.target.value)} placeholder="linkedin.com/in/you" />
            </label>
          </div>
          <label>
            Summary
            <textarea rows={3} value={d.summary} onChange={(e) => set("summary", e.target.value)} />
          </label>

          <h3>Experience</h3>
          {d.jobs.map((j, i) => (
            <fieldset key={i} className="resume-block">
              <div className="grid">
                <label>
                  Job title
                  <input value={j.title} onChange={(e) => setJob(i, { title: e.target.value })} />
                </label>
                <label>
                  Company
                  <input value={j.company} onChange={(e) => setJob(i, { company: e.target.value })} />
                </label>
                <label>
                  Dates
                  <input value={j.dates} onChange={(e) => setJob(i, { dates: e.target.value })} placeholder="Jan 2024 - Present" />
                </label>
              </div>
              <label>
                What you did (one point per line)
                <textarea rows={4} value={j.bullets} onChange={(e) => setJob(i, { bullets: e.target.value })} />
              </label>
              {d.jobs.length > 1 && (
                <button type="button" onClick={() => set("jobs", d.jobs.filter((_, x) => x !== i))}>
                  Remove this job
                </button>
              )}
            </fieldset>
          ))}
          <button type="button" onClick={() => set("jobs", [...d.jobs, { ...EMPTY_JOB }])}>
            + Add job
          </button>

          <h3>Education</h3>
          {d.schools.map((s, i) => (
            <fieldset key={i} className="resume-block">
              <div className="grid">
                <label>
                  Degree
                  <input value={s.degree} onChange={(e) => setSchool(i, { degree: e.target.value })} />
                </label>
                <label>
                  School
                  <input value={s.school} onChange={(e) => setSchool(i, { school: e.target.value })} />
                </label>
                <label>
                  Dates
                  <input value={s.dates} onChange={(e) => setSchool(i, { dates: e.target.value })} />
                </label>
              </div>
              {d.schools.length > 1 && (
                <button type="button" onClick={() => set("schools", d.schools.filter((_, x) => x !== i))}>
                  Remove
                </button>
              )}
            </fieldset>
          ))}
          <button type="button" onClick={() => set("schools", [...d.schools, { ...EMPTY_SCHOOL }])}>
            + Add education
          </button>

          <label>
            Skills (comma separated)
            <textarea rows={2} value={d.skills} onChange={(e) => set("skills", e.target.value)} placeholder="React, Python, SQL" />
          </label>
        </div>
      </div>

      <div className="resume-side">
        <div className="resume-controls">
          <div className="template-picker" role="radiogroup" aria-label="Template">
            {TEMPLATES.map((t) => (
              <button
                key={t.id}
                type="button"
                role="radio"
                aria-checked={template === t.id}
                className={template === t.id ? "template-option selected" : "template-option"}
                onClick={() => pickTemplate(t.id)}
                title={t.hint}
              >
                {t.label}
              </button>
            ))}
          </div>
          <button type="button" className="primary" onClick={() => window.print()}>
            Download PDF
          </button>
        </div>
        <p className="hint">In the print window choose "Save as PDF" as the printer.</p>

        <div className="picker-row">
          <label>
            Save as version name
            <input value={saveName} onChange={(e) => setSaveName(e.target.value)} placeholder={d.name || "My resume"} maxLength={100} />
          </label>
          <button type="button" onClick={() => void save()} disabled={busy}>
            {busy ? "Saving..." : "Save to my resumes"}
          </button>
        </div>
        {message && <p className="hint">{message}</p>}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <Preview d={d} template={template} />
      </div>
    </div>
  );
}