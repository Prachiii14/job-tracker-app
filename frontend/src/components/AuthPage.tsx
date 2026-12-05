import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";

export default function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register" | "forgot">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (mode === "forgot") setNotice((await api.forgotPassword(email)).detail);
      else if (mode === "login") await login(email, password);
      else await register(name, email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <form className="auth-card" onSubmit={submit}>
        <h1>Job Tracker</h1>
        <p className="muted">Keep every application, interview and follow-up in one place.</p>

        {mode === "register" && (
          <label>
            Name
            <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} autoComplete="name" />
          </label>
        )}
        <label>
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </label>
        {mode !== "forgot" && (
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === "register" ? 8 : 1}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
          {mode === "register" && <span className="hint">At least 8 characters</span>}
        </label>
        )}

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        {notice && (
          <p className="success" role="status">
            {notice}
          </p>
        )}

        {mode === "register" && (
          <p className="hint">
            We record basic usage (when you log in and add or move applications) to see how the app is used. Your notes,
            job descriptions and resume are never shared with the admin.
          </p>
        )}

        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Please wait..." : mode === "login" ? "Log in" : mode === "forgot" ? "Send reset link" : "Create account"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError("");
            setNotice("");
          }}
        >
          {mode === "login" ? "New here? Create an account" : "Have an account? Log in"}
        </button>
        {mode === "login" && (
          <button
            type="button"
            className="link"
            onClick={() => {
              setMode("forgot");
              setError("");
            }}
          >
            Forgot password?
          </button>
        )}
        <footer className="credit">
          <span>Built by Prachi Sinha</span>
          <span className="credit-links">
            <a href="https://www.linkedin.com/in/prachi-sinha-289abb283/" target="_blank" rel="noopener noreferrer">
              LinkedIn
            </a>
            <a href="https://www.instagram.com/__prachisinha" target="_blank" rel="noopener noreferrer">
              Instagram
            </a>
          </span>
        </footer>
      </form>
    </main>
  );
}