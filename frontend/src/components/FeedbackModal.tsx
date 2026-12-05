import { useEffect, useState } from "react";
import { api } from "../api";
import { FEEDBACK_LABELS } from "../types";
import type { FeedbackCategory } from "../types";

export default function FeedbackModal({ onClose }: { onClose: () => void }) {
  const [category, setCategory] = useState<FeedbackCategory>("idea");
  const [rating, setRating] = useState<number | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.sendFeedback(category, message.trim(), rating);
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send your feedback");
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
      <div className="modal" role="dialog" aria-modal="true" aria-label="Send feedback">
        <header className="modal-head">
          <h2>Send feedback</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </header>

        {sent ? (
          <>
            <p className="success" role="status">
              Thank you! Your feedback was sent.
            </p>
            <button type="button" className="primary" onClick={onClose}>
              Close
            </button>
          </>
        ) : (
          <form className="form" onSubmit={submit}>
            <p className="muted">
              Tell us what to add or fix. The admin can read this message together with your name and email.
            </p>
            <label>
              Type
              <select value={category} onChange={(e) => setCategory(e.target.value as FeedbackCategory)}>
                {(Object.keys(FEEDBACK_LABELS) as FeedbackCategory[]).map((c) => (
                  <option key={c} value={c}>
                    {FEEDBACK_LABELS[c]}
                  </option>
                ))}
              </select>
            </label>
            <div role="radiogroup" aria-label="Rating (optional)">
              <span className="hint">How do you like the app? (optional)</span>
              <div className="rating">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    role="radio"
                    aria-checked={rating === n}
                    aria-label={`${n} out of 5`}
                    className={rating !== null && n <= rating ? "star on" : "star"}
                    onClick={() => setRating(rating === n ? null : n)}
                  >
                    ★
                  </button>
                ))}
              </div>
            </div>
            <label>
              Your message
              <textarea
                rows={5}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                required
                minLength={5}
                maxLength={2000}
                placeholder="e.g. I wish I could track salary offers"
              />
              <span className="hint">{message.length}/2000</span>
            </label>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button type="submit" className="primary" disabled={busy || message.trim().length < 5}>
              {busy ? "Sending..." : "Send"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}