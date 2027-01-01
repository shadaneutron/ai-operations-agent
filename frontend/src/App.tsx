import { useCallback, useEffect, useMemo, useState } from "react";

import { Sidebar, type Section } from "./components/Sidebar";
import { Loading } from "./components/States";
import { Api, ApiError } from "./lib/api";
import { dictionaries, type Lang } from "./lib/i18n";
import type { AuthResponse, User, Workspace } from "./lib/types";
import { ApprovalsPage } from "./pages/Approvals";
import { AuditPage } from "./pages/Audit";
import { InboxPage } from "./pages/Inbox";
import { KnowledgePage } from "./pages/Knowledge";
import { LoginPage } from "./pages/Login";
import { RequestDetailPage } from "./pages/RequestDetail";
import { RulesPage } from "./pages/Rules";
import { TasksPage } from "./pages/Tasks";

const LANGUAGE_KEY = "wasl-language";
const SESSION_KEY = "wasl-session";

interface Session {
  token: string;
  user: User;
  workspaces: Workspace[];
  workspaceId: string;
}

function storedLanguage(): Lang {
  return localStorage.getItem(LANGUAGE_KEY) === "en" ? "en" : "ar";
}

function storedSession(): { token: string; workspaceId: string } | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { token?: string; workspaceId?: string };
    if (!parsed.token) return null;
    return { token: parsed.token, workspaceId: parsed.workspaceId ?? "" };
  } catch {
    return null;
  }
}

function sessionFromAuth(auth: AuthResponse, preferredWorkspaceId?: string): Session | null {
  const workspace =
    auth.workspaces.find((item) => item.id === preferredWorkspaceId) ??
    auth.workspaces[0];
  if (!workspace) return null;
  return {
    token: auth.access_token,
    user: auth.user,
    workspaces: auth.workspaces,
    workspaceId: workspace.id,
  };
}

export default function App() {
  const [lang, setLang] = useState<Lang>(storedLanguage);
  const t = dictionaries[lang];

  // undefined = still validating a stored token; null = signed out.
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [section, setSection] = useState<Section>("inbox");
  const [openRequestId, setOpenRequestId] = useState<string | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<number | null>(null);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    localStorage.setItem(LANGUAGE_KEY, lang);
  }, [lang]);

  const signOut = useCallback(() => {
    localStorage.removeItem(SESSION_KEY);
    setSession(null);
    setSection("inbox");
    setOpenRequestId(null);
    setPendingApprovals(null);
  }, []);

  const adoptSession = useCallback((next: Session) => {
    localStorage.setItem(
      SESSION_KEY,
      JSON.stringify({ token: next.token, workspaceId: next.workspaceId }),
    );
    setSession(next);
  }, []);

  // Validate a stored token against the API before showing the shell.
  useEffect(() => {
    const stored = storedSession();
    if (!stored) {
      setSession(null);
      return;
    }
    let cancelled = false;
    new Api(stored.token, stored.workspaceId)
      .me()
      .then((auth) => {
        if (cancelled) return;
        const restored = sessionFromAuth(auth, stored.workspaceId);
        if (restored) adoptSession(restored);
        else signOut();
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        // 401 (or any failure to validate) → back to login.
        if (err instanceof ApiError && err.status !== 401) {
          // Server unreachable: still require a fresh login rather
          // than showing a shell backed by an unverified token.
        }
        signOut();
      });
    return () => {
      cancelled = true;
    };
  }, [adoptSession, signOut]);

  const api = useMemo(
    () => (session ? new Api(session.token, session.workspaceId) : null),
    [session],
  );

  const refreshBadge = useCallback(() => {
    if (!api) return;
    api
      .metrics()
      .then((metrics) => setPendingApprovals(metrics.approvals_pending))
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) signOut();
      });
  }, [api, signOut]);

  useEffect(() => {
    refreshBadge();
  }, [refreshBadge, section, openRequestId]);

  const toggleLanguage = useCallback(
    () => setLang((current) => (current === "ar" ? "en" : "ar")),
    [],
  );

  if (session === undefined) {
    return (
      <main className="login-page">
        <Loading t={t} />
        <p className="muted">{t.auth.checkingSession}</p>
      </main>
    );
  }

  if (!session || !api) {
    return (
      <LoginPage
        t={t}
        lang={lang}
        onToggleLanguage={toggleLanguage}
        onAuthenticated={(auth) => {
          const next = sessionFromAuth(auth);
          if (next) adoptSession(next);
        }}
      />
    );
  }

  const workspace = session.workspaces.find((item) => item.id === session.workspaceId);
  const pageProps = { api, t, lang };

  function navigate(next: Section) {
    setSection(next);
    setOpenRequestId(null);
  }

  function openRequest(requestId: string) {
    setSection("inbox");
    setOpenRequestId(requestId);
  }

  return (
    <div className="shell">
      <Sidebar
        t={t}
        section={section}
        pendingApprovals={pendingApprovals}
        onNavigate={navigate}
      />
      <div className="shell-main">
        <header className="topbar">
          <div className="topbar-workspace">
            <span className="muted small">{t.shell.workspace}</span>
            {session.workspaces.length > 1 ? (
              <select
                value={session.workspaceId}
                aria-label={t.shell.workspace}
                onChange={(e) =>
                  adoptSession({ ...session, workspaceId: e.target.value })
                }
              >
                {session.workspaces.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            ) : (
              <strong>{workspace?.name ?? "—"}</strong>
            )}
            <span className="disclaimer-chip">{t.disclaimerShort}</span>
          </div>
          <div className="topbar-actions">
            <span className="muted small topbar-user">
              {t.shell.signedInAs} {session.user.full_name}
            </span>
            <button type="button" className="btn btn-ghost" onClick={toggleLanguage}>
              {t.languageName}
            </button>
            <button type="button" className="btn btn-secondary" onClick={signOut}>
              {t.shell.logout}
            </button>
          </div>
        </header>

        <main className="content" key={session.workspaceId}>
          {openRequestId ? (
            <RequestDetailPage
              {...pageProps}
              requestId={openRequestId}
              onBack={() => setOpenRequestId(null)}
              onApprovalsChanged={refreshBadge}
            />
          ) : section === "inbox" ? (
            <InboxPage {...pageProps} onOpenRequest={openRequest} />
          ) : section === "approvals" ? (
            <ApprovalsPage
              {...pageProps}
              onOpenRequest={openRequest}
              onApprovalsChanged={refreshBadge}
            />
          ) : section === "tasks" ? (
            <TasksPage {...pageProps} onOpenRequest={openRequest} />
          ) : section === "knowledge" ? (
            <KnowledgePage {...pageProps} />
          ) : section === "rules" ? (
            <RulesPage {...pageProps} />
          ) : (
            <AuditPage {...pageProps} />
          )}
        </main>
      </div>
    </div>
  );
}
