import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";

export default function ResetPassword({ token, onDone }: { token: string; onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (password !== again) {
      setError("The two passwords are not the same.");
      return;
    }
    setBusy(true);
    try {
      await api.resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change the password");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <form className="auth-card" onSubmit={submit}>
        <h1>Choose a new password</h1>
        {done ? (
          <>
            <p className="success" role="status">
              Password changed. You can log in now.
            </p>
            <button type="button" className="primary" onClick={onDone}>
              Go to login
            </button>
          </>
        ) : (
          <>
            <label>
              New password
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoComplete="new-password" />
              <span className="hint">At least 8 characters</span>
            </label>
            <label>
              Type it again
              <input type="password" value={again} onChange={(e) => setAgain(e.target.value)} required minLength={8} autoComplete="new-password" />
            </label>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button className="primary" type="submit" disabled={busy}>
              {busy ? "Please wait..." : "Change password"}
            </button>
            <button type="button" className="link" onClick={onDone}>
              Back to login
            </button>
          </>
        )}
      </form>
    </main>
  );
}