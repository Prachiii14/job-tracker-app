import { useEffect, useState } from "react";
import { api } from "../api";
import type { ResumeVersion } from "../types";

interface Props {
  text: string;
  onPick: (content: string) => void;
}

/** Choose a saved resume to fill the box, or save the current text under a name. */
export default function ResumePicker({ text, onPick }: Props) {
  const [versions, setVersions] = useState<ResumeVersion[]>([]);
  const [selected, setSelected] = useState<number | "">("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .resumes()
      .then((v) => {
        if (!cancelled) setVersions(v);
      })
      .catch(() => {
        /* the picker is optional; the text box still works */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const current = versions.find((v) => v.id === selected);
  const enough = text.trim().length >= 50;

  async function run(action: () => Promise<string>) {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      setMessage(await action());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  const saveNew = () =>
    run(async () => {
      const created = await api.addResume(name.trim(), text);
      setVersions((v) => [...v, created].sort((a, b) => a.name.localeCompare(b.name)));
      setSelected(created.id);
      setName("");
      return `Saved as "${created.name}".`;
    });

  const overwrite = () =>
    run(async () => {
      if (!current || !window.confirm(`Replace the saved "${current.name}" resume with the text in the box?`)) return "";
      const updated = await api.updateResume(current.id, { content: text });
      setVersions((v) => v.map((x) => (x.id === updated.id ? updated : x)));
      return `Updated "${updated.name}".`;
    });

  const remove = () =>
    run(async () => {
      if (!current || !window.confirm(`Delete the saved "${current.name}" resume?`)) return "";
      await api.deleteResume(current.id);
      setVersions((v) => v.filter((x) => x.id !== current.id));
      setSelected("");
      return "Deleted.";
    });

  return (
    <div className="resume-picker">
      <div className="picker-row">
        <label>
          Saved resumes
          <select
            value={selected}
            onChange={(e) => {
              const id = e.target.value === "" ? "" : Number(e.target.value);
              setSelected(id);
              const found = versions.find((v) => v.id === id);
              if (found) onPick(found.content);
            }}
          >
            <option value="">{versions.length ? "Choose one..." : "None saved yet"}</option>
            {versions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </select>
        </label>
        {current && (
          <>
            <button type="button" disabled={busy || !enough} onClick={() => void overwrite()}>
              Update with box text
            </button>
            <button type="button" className="danger" disabled={busy} onClick={() => void remove()}>
              Delete
            </button>
          </>
        )}
      </div>
      <div className="picker-row">
        <label>
          Save the text below as
          <input value={name} maxLength={100} placeholder="e.g. Analyst" onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="button" disabled={busy || !enough || !name.trim()} onClick={() => void saveNew()}>
          Save resume
        </button>
      </div>
      {message && (
        <p className="success" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}