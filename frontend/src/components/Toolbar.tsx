import { useRef, useState } from "react";
import type { ChangeEvent } from "react";
import { api } from "../api";
import { STATUSES, STATUS_LABELS } from "../types";
import type { ImportResult, Status } from "../types";

interface Props {
  query: string;
  onQuery: (q: string) => void;
  status: Status | "all";
  onStatus: (s: Status | "all") => void;
  onImported: () => Promise<void>;
}

export default function Toolbar({ query, onQuery, status, onStatus, onImported }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function exportCsv() {
    setError("");
    try {
      await api.exportCsv();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not export");
    }
  }

  async function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // so the same file can be chosen again
    if (!file) return;
    setError("");
    setResult(null);
    if (file.size > 1_000_000) {
      setError("That file is too large (limit about 1 MB).");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.importCsv(await file.text()));
      await onImported();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not import the file");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="toolbar">
      <div className="toolbar-row">
        <input
          type="search"
          className="search"
          placeholder="Search company, role, location or notes"
          aria-label="Search applications"
          value={query}
          maxLength={100}
          onChange={(e) => onQuery(e.target.value)}
        />
        <select aria-label="Filter by status" value={status} onChange={(e) => onStatus(e.target.value as Status | "all")}>
          <option value="all">All columns</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABELS[s]}
            </option>
          ))}
        </select>
        <span className="spacer" />
        <button type="button" onClick={() => void exportCsv()}>
          Export CSV
        </button>
        <button type="button" disabled={busy} onClick={() => fileRef.current?.click()}>
          {busy ? "Importing..." : "Import CSV"}
        </button>
        <input ref={fileRef} type="file" accept=".csv,text/csv" hidden onChange={(e) => void onFile(e)} />
      </div>
      {result && (
        <p className="success" role="status">
          Imported {result.created} application{result.created === 1 ? "" : "s"}
          {result.skipped > 0 && `, skipped ${result.skipped} that already exist`}
          {result.errors.length > 0 && `, ${result.errors.length} row${result.errors.length === 1 ? "" : "s"} had problems`}.
        </p>
      )}
      {result && result.errors.length > 0 && (
        <ul className="import-errors">
          {result.errors.slice(0, 10).map((er, i) => (
            <li key={i}>
              {er.line > 0 ? `Line ${er.line}: ` : ""}
              {er.message}
            </li>
          ))}
          {result.errors.length > 10 && <li>...and {result.errors.length - 10} more</li>}
        </ul>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <p className="hint">CSV columns: company, role (required), status, location, job_url, salary, applied_date, reminder_date, reminder_note, notes.</p>
    </div>
  );
}