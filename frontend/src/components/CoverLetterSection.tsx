import { useState } from "react";
import { api } from "../api";
import type { CoverLetter } from "../types";

interface Props {
  applicationId: number;
  resume: string;
  hasDescription: boolean;
}

export default function CoverLetterSection({ applicationId, resume, hasDescription }: Props) {
  const [result, setResult] = useState<CoverLetter | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  async function write() {
    setError("");
    setCopied(false);
    setBusy(true);
    try {
      const r = await api.coverLetter(applicationId, resume);
      setResult(r);
      setText(r.letter);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not write the cover letter");
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setError("Could not copy. Select the text and copy it by hand.");
    }
  }

  return (
    <section className="tips cover-letter">
      <h3>Cover letter (AI)</h3>
      <p className="muted">
        Written from your resume text above and this job description. Sentences with numbers that are not in your resume
        are removed. Read it and edit it before you send it.
      </p>
      <button type="button" onClick={() => void write()} disabled={busy || resume.trim().length < 50 || !hasDescription}>
        {busy ? "Writing..." : result ? "Write again" : "Write cover letter"}
      </button>
      {!hasDescription && <p className="hint">Add and save a job description to enable this.</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {result && (
        <>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={14} maxLength={6000} aria-label="Cover letter" />
          {result.dropped > 0 && (
            <p className="muted">
              {result.dropped} sentence{result.dropped === 1 ? "" : "s"} removed because of numbers not found in your resume.
            </p>
          )}
          <div className="actions">
            <span className="spacer" />
            <button type="button" onClick={() => void copy()}>
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}