import { useEffect, useState } from "react";
import { api } from "../api";
import { ROUND_OUTCOME_LABELS } from "../types";
import type { InterviewRound, RoundInput, RoundOutcome } from "../types";
import { formatDay } from "./Card";

const ROUND_TYPES = ["Online test", "HR", "Technical", "Managerial", "Group discussion", "Other"];
const OUTCOMES = Object.keys(ROUND_OUTCOME_LABELS) as RoundOutcome[];

const emptyRound = (): RoundInput => ({
  round_type: "Online test",
  scheduled_on: null,
  outcome: "pending",
  questions: null,
  learnings: null,
});

const orNull = (v: string) => (v.trim() === "" ? null : v);

export default function RoundsSection({ applicationId }: { applicationId: number }) {
  const [rounds, setRounds] = useState<InterviewRound[]>([]);
  const [draft, setDraft] = useState<(RoundInput & { id?: number }) | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .rounds(applicationId)
      .then((r) => {
        if (!cancelled) setRounds(r);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load rounds");
      });
    return () => {
      cancelled = true;
    };
  }, [applicationId]);

  async function save() {
    if (!draft) return;
    setError("");
    setBusy(true);
    const { id, ...input } = draft;
    try {
      if (id === undefined) {
        const created = await api.addRound(applicationId, input);
        setRounds((r) => [...r, created]);
      } else {
        const updated = await api.updateRound(applicationId, id, input);
        setRounds((r) => r.map((x) => (x.id === id ? updated : x)));
      }
      setDraft(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the round");
    } finally {
      setBusy(false);
    }
  }

  async function remove(round: InterviewRound) {
    if (!window.confirm(`Delete the ${round.round_type} round?`)) return;
    setError("");
    try {
      await api.deleteRound(applicationId, round.id);
      setRounds((r) => r.filter((x) => x.id !== round.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the round");
    }
  }

  return (
    <section className="tips rounds">
      <h3>Interview rounds</h3>
      <p className="muted">Note what was asked and what you learned, so the next round is easier.</p>

      {rounds.map((r) => (
        <div className="change" key={r.id}>
          <div className="row-between">
            <strong>
              {r.round_type}
              {r.scheduled_on && <span className="muted"> · {formatDay(r.scheduled_on)}</span>}
            </strong>
            <span className={`badge outcome-${r.outcome}`}>{ROUND_OUTCOME_LABELS[r.outcome]}</span>
          </div>
          {r.questions && (
            <p>
              <span className="muted">Asked: </span>
              {r.questions}
            </p>
          )}
          {r.learnings && (
            <p>
              <span className="muted">Learned: </span>
              {r.learnings}
            </p>
          )}
          <div className="actions">
            <button type="button" onClick={() => setDraft({ ...r })}>
              Edit
            </button>
            <button type="button" className="danger" onClick={() => void remove(r)}>
              Delete
            </button>
          </div>
        </div>
      ))}
      {rounds.length === 0 && !draft && <p className="muted">No rounds yet.</p>}

      {draft ? (
        <div className="change form">
          <div className="grid">
            <label>
              Round
              <input
                list="round-types"
                value={draft.round_type}
                maxLength={60}
                onChange={(e) => setDraft({ ...draft, round_type: e.target.value })}
              />
              <datalist id="round-types">
                {ROUND_TYPES.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
            </label>
            <label>
              Date
              <input
                type="date"
                value={draft.scheduled_on ?? ""}
                onChange={(e) => setDraft({ ...draft, scheduled_on: e.target.value || null })}
              />
            </label>
            <label>
              Result
              <select value={draft.outcome} onChange={(e) => setDraft({ ...draft, outcome: e.target.value as RoundOutcome })}>
                {OUTCOMES.map((o) => (
                  <option key={o} value={o}>
                    {ROUND_OUTCOME_LABELS[o]}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label>
            Questions asked
            <textarea
              rows={3}
              maxLength={5000}
              value={draft.questions ?? ""}
              onChange={(e) => setDraft({ ...draft, questions: orNull(e.target.value) })}
            />
          </label>
          <label>
            What I learned
            <textarea
              rows={3}
              maxLength={5000}
              value={draft.learnings ?? ""}
              onChange={(e) => setDraft({ ...draft, learnings: orNull(e.target.value) })}
            />
          </label>
          <div className="actions">
            <span className="spacer" />
            <button type="button" onClick={() => setDraft(null)}>
              Cancel
            </button>
            <button type="button" className="primary" disabled={busy || !draft.round_type.trim()} onClick={() => void save()}>
              {busy ? "Saving..." : "Save round"}
            </button>
          </div>
        </div>
      ) : (
        <button type="button" onClick={() => setDraft(emptyRound())}>
          + Add round
        </button>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}