import { useState, type FormEvent } from "react";

import { InlineError } from "../components/States";
import { authRequest } from "../lib/api";
import type { Lang, Strings } from "../lib/i18n";
import type { AuthResponse } from "../lib/types";

// Seeded demo account (backend/app/seed.py). Shown as a hint only;
// the credentials still go through the real login endpoint.
const DEMO_EMAIL = "demo@wasl.local";
const DEMO_PASSWORD = "demo12345";

export function LoginPage({
  t,
  lang,
  onToggleLanguage,
  onAuthenticated,
}: {
  t: Strings;
  lang: Lang;
  onToggleLanguage: () => void;
  onAuthenticated: (auth: AuthResponse) => void;
}) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const auth =
        mode === "login"
          ? await authRequest("/auth/login", { email, password })
          : await authRequest("/auth/register", {
              email,
              password,
              full_name: fullName,
              workspace_name: workspaceName,
            });
      onAuthenticated(auth);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-page" lang={lang}>
      <div className="login-topbar">
        <button type="button" className="btn btn-ghost" onClick={onToggleLanguage}>
          {t.languageName}
        </button>
      </div>

      <section className="login-card">
        <div className="brand brand-large">
          <span className="brand-mark" aria-hidden="true">
            و
          </span>
          <span className="brand-text">
            <strong>{t.appName}</strong>
            <small>{t.disclaimerShort}</small>
          </span>
        </div>
        <p className="login-tagline">{t.tagline}</p>

        <h1>{mode === "login" ? t.auth.loginTitle : t.auth.registerTitle}</h1>

        <form className="form" onSubmit={submit}>
          {mode === "register" && (
            <>
              <label className="field">
                <span>{t.auth.fullName}</span>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                  minLength={2}
                  autoComplete="name"
                />
              </label>
              <label className="field">
                <span>{t.auth.workspaceName}</span>
                <input
                  value={workspaceName}
                  onChange={(e) => setWorkspaceName(e.target.value)}
                  required
                  minLength={2}
                />
              </label>
            </>
          )}
          <label className="field">
            <span>{t.auth.email}</span>
            <input
              type="email"
              dir="ltr"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </label>
          <label className="field">
            <span>{t.auth.password}</span>
            <input
              type="password"
              dir="ltr"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === "register" ? 8 : undefined}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
          </label>

          <InlineError message={error} />

          <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
            {mode === "login" ? t.auth.loginButton : t.auth.registerButton}
          </button>
        </form>

        {mode === "register" && <p className="muted small">{t.auth.registerNote}</p>}

        <button
          type="button"
          className="btn btn-ghost btn-block"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError(null);
          }}
        >
          {mode === "login" ? t.auth.toRegister : t.auth.toLogin}
        </button>

        {mode === "login" && (
          <div className="demo-hint">
            <p className="muted small">
              {t.auth.demoHint}{" "}
              <span dir="ltr">
                {DEMO_EMAIL} / {DEMO_PASSWORD}
              </span>
            </p>
            <button
              type="button"
              className="btn btn-secondary btn-small"
              onClick={() => {
                setEmail(DEMO_EMAIL);
                setPassword(DEMO_PASSWORD);
              }}
            >
              {t.auth.useDemo}
            </button>
          </div>
        )}
      </section>

      <p className="login-disclaimer">{t.disclaimerLong}</p>
    </main>
  );
}
