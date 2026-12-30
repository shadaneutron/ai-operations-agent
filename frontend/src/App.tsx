import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { RunTimeline } from "./components/RunTimeline";
import { ApiClient, publicRequest } from "./lib/api";
import { dictionaries, label, type Dictionary, type Language } from "./lib/i18n";
import type {
  AgentRun,
  Approval,
  AuditEvent,
  AuthResponse,
  AutomationRule,
  Citation,
  CompanyDocument,
  IncomingRequest,
  Metrics,
  Task,
} from "./lib/types";

type View = "overview" | "inbox" | "approvals" | "tasks" | "documents" | "rules" | "audit";

const views: View[] = ["overview", "inbox", "approvals", "tasks", "documents", "rules", "audit"];
const categoryValues = ["billing", "technical_support", "complaint", "scheduling", "sales", "general"];

function LanguageToggle({ language, onChange }: { language: Language; onChange: (language: Language) => void }) {
  return (
    <div className="language-toggle" role="group" aria-label="Language / اللغة">
      <button type="button" className={language === "ar" ? "active" : ""} onClick={() => onChange("ar")}>العربية</button>
      <button type="button" className={language === "en" ? "active" : ""} onClick={() => onChange("en")}>English</button>
    </div>
  );
}

function storedAuth(): AuthResponse | null {
  try {
    return JSON.parse(localStorage.getItem("wasl-auth") ?? "null") as AuthResponse | null;
  } catch {
    return null;
  }
}

export default function App() {
  const [auth, setAuth] = useState<AuthResponse | null>(storedAuth);
  const [language, setLanguage] = useState<Language>(() => (localStorage.getItem("wasl-language") === "en" ? "en" : "ar"));
  const t = dictionaries[language];

  useEffect(() => {
    localStorage.setItem("wasl-language", language);
    document.documentElement.lang = language;
    document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
  }, [language]);
  const [view, setView] = useState<View>("overview");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [requests, setRequests] = useState<IncomingRequest[]>([]);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [documents, setDocuments] = useState<CompanyDocument[]>([]);
  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [selectedRequestId, setSelectedRequestId] = useState("");
  const [searchHits, setSearchHits] = useState<Citation[]>([]);

  const workspace = auth?.workspaces[0];
  const api = useMemo(
    () => (auth && workspace ? new ApiClient(auth.access_token, workspace.id) : null),
    [auth, workspace],
  );

  const refresh = useCallback(async () => {
    if (!api) return;
    setLoading(true);
    setError("");
    try {
      const [nextMetrics, nextRequests, nextRuns, nextApprovals, nextTasks, nextDocuments, nextRules, nextAudit] =
        await Promise.all([
          api.get<Metrics>("/metrics"),
          api.get<IncomingRequest[]>("/requests"),
          api.get<AgentRun[]>("/runs"),
          api.get<Approval[]>("/approvals"),
          api.get<Task[]>("/tasks"),
          api.get<CompanyDocument[]>("/documents"),
          api.get<AutomationRule[]>("/rules"),
          api.get<AuditEvent[]>("/audit-events"),
        ]);
      setMetrics(nextMetrics);
      setRequests(nextRequests);
      setRuns(nextRuns);
      setApprovals(nextApprovals);
      setTasks(nextTasks);
      setDocuments(nextDocuments);
      setRules(nextRules);
      setAudit(nextAudit);
      setSelectedRequestId((current) => current || nextRequests[0]?.id || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : t.loadError);
    } finally {
      setLoading(false);
    }
  }, [api, t]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (!auth || !workspace || !api) {
    return <AuthScreen t={t} language={language} onLanguageChange={setLanguage} onAuth={(next) => { localStorage.setItem("wasl-auth", JSON.stringify(next)); setAuth(next); }} />;
  }

  const selectedRequest = requests.find((item) => item.id === selectedRequestId);
  const selectedRun = runs.find((run) => run.request_id === selectedRequestId);
  const pendingApprovals = approvals.filter((approval) => approval.status === "pending");

  async function runAgent(requestId: string) {
    if (!api) return;
    setLoading(true);
    setError("");
    try {
      const run = await api.post<AgentRun>(`/requests/${requestId}/runs`);
      await api.post<AgentRun>(`/runs/${run.id}/process`);
      await refresh();
      setView("inbox");
    } catch (err) {
      setError(err instanceof Error ? err.message : t.runError);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">و</span>
          <div>
            <strong>Wasl Ops</strong>
            <small>{t.brandSubtitle}</small>
          </div>
        </div>
        <div className="workspace-box">
          <strong>{workspace.name}</strong>
          <small>{auth.user.full_name} · {label(t.roles, workspace.role)}</small>
        </div>
        <nav>
          {views.map((item) => (
            <button key={item} className={view === item ? "active" : ""} onClick={() => setView(item)}>
              {t.nav[item]}
              {item === "approvals" && pendingApprovals.length > 0 && <span>{pendingApprovals.length}</span>}
            </button>
          ))}
        </nav>
        <LanguageToggle language={language} onChange={setLanguage} />
        <button
          className="ghost"
          onClick={() => {
            localStorage.removeItem("wasl-auth");
            setAuth(null);
          }}
        >
          {t.logout}
        </button>
      </aside>

      <main>
        <header className="page-head">
          <div>
            <h1>{t.nav[view]}</h1>
            <p>{t.pageDescription}</p>
          </div>
          <button onClick={() => void refresh()} disabled={loading}>{loading ? t.loading : t.refresh}</button>
        </header>
        {error && <p className="error panel">{error}</p>}
        {loading && <div className="panel" aria-label={t.loading}><div className="skeleton" /><p className="muted">{t.loadingWorkspace}</p></div>}

        {view === "overview" && (
          <>
            <section className="demo-flow" aria-label={t.demoFlowLabel}>
              {t.demoFlow.map(([title, description]) => (
                <article key={title}><strong>{title}</strong><span>{description}</span></article>
              ))}
            </section>
            <section className="metric-grid">
              <Metric label={t.metrics.requests} value={metrics?.requests_total ?? 0} />
              <Metric label={t.metrics.runs} value={metrics?.runs_total ?? 0} />
              <Metric label={t.metrics.approvals} value={metrics?.approvals_pending ?? 0} />
              <Metric label={t.metrics.tasks} value={metrics?.tasks_open ?? 0} />
              <Metric label={t.metrics.documents} value={metrics?.documents_total ?? 0} />
              <Metric label={t.metrics.rules} value={metrics?.automation_rules_enabled ?? 0} />
            </section>
            <section className="panel">
              <h3>{t.categoryDistribution}</h3>
              <div className="chips">
                {Object.entries(metrics?.requests_by_category ?? {}).map(([category, count]) => (
                  <span key={category}>{label(t.categories, category)}: {count}</span>
                ))}
                {!metrics?.requests_total && <span>{t.noRequestsYet}</span>}
              </div>
<p className="muted">{t.demoDataNote}</p>
            </section>
            <NewRequestForm t={t} api={api} onCreated={async (request) => { setSelectedRequestId(request.id); await refresh(); }} onRun={runAgent} />
          </>
        )}

        {view === "inbox" && (
          <div className="two-column">
            <section className="panel">
              <h3>{t.inboxTitle}</h3>
              {!requests.length && <p className="muted">{t.noRequests}</p>}
              <div className="list">
                {requests.map((request) => (
                  <button
                    key={request.id}
                    className={`list-item ${request.id === selectedRequestId ? "selected" : ""}`}
                    onClick={() => setSelectedRequestId(request.id)}
                  >
                    <strong>{request.subject}</strong>
                    <small>
                      {label(t.categories, request.category)} · {label(t.priorities, request.priority)} · {t.confidence}{" "}
                      {Math.round(request.confidence * 100)}% · {t.urgency} {Math.round(request.urgency_score * 100)}%
                    </small>
                    <span className={`status status-${request.status}`}>{label(t.statuses, request.status)}</span>
                  </button>
                ))}
              </div>
            </section>
            <div>
              {selectedRequest ? (
                <>
                  <section className="panel">
                    <div className="row-between">
                      <h3>{selectedRequest.subject}</h3>
                      <button onClick={() => void runAgent(selectedRequest.id)} disabled={loading}>{t.runAgent}</button>
                    </div>
                    <p>{selectedRequest.body}</p>
                    <div className="chips">
                      <span>{t.language}: {label(t.languages, selectedRequest.language)}</span>
                      <span>{t.sentiment}: {label(t.sentiments, selectedRequest.sentiment)}</span>
                      <span>{t.channel}: {label(t.channels, selectedRequest.channel)}</span>
                      {Object.entries(selectedRequest.entities).map(([key, value]) => (
                        <span key={key}>{key}: {String(value)}</span>
                      ))}
                    </div>
                  </section>
                  {selectedRun ? <RunTimeline run={selectedRun} t={t} /> : <p className="panel muted">{t.agentNotRun}</p>}
                </>
              ) : (
                <p className="panel muted">{t.selectRequest}</p>
              )}
            </div>
          </div>
        )}

        {view === "approvals" && (
          <section className="stack">
            {!pendingApprovals.length && <p className="panel muted">{t.noApprovals}</p>}
            {pendingApprovals.map((approval) => (
              <article className="panel" key={approval.id}>
                <div className="row-between">
                  <h3>{approval.title}</h3>
                  <code>{approval.tool_name}</code>
                </div>
                {typeof approval.payload.body === "string" && <blockquote>{approval.payload.body}</blockquote>}
                <details>
                  <summary>{t.payload}</summary>
                  <pre>{JSON.stringify(approval.payload, null, 2)}</pre>
                </details>
                <div className="actions">
                  <button onClick={async () => { await api.post(`/approvals/${approval.id}/approve`); await refresh(); }}>{t.approveAndRun}</button>
                  <button className="danger" onClick={async () => { await api.post(`/approvals/${approval.id}/reject`); await refresh(); }}>{t.reject}</button>
                </div>
              </article>
            ))}
          </section>
        )}

        {view === "tasks" && (
          <section className="panel">
            {!tasks.length && <p className="muted">{t.noTasks}</p>}
            <div className="list">
              {tasks.map((task) => (
                <div className="list-item static" key={task.id}>
                  <strong>{task.title}</strong>
                  <small>{label(t.priorities, task.priority)} · {task.source} · {label(t.statuses, task.status)}</small>
                  {task.status !== "done" && (
                    <button onClick={async () => { await api.patch(`/tasks/${task.id}`, { status: "done" }); await refresh(); }}>
                      {t.finish}
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {view === "documents" && (
          <div className="two-column">
            <DocumentForm t={t} api={api} onCreated={refresh} />
            <section className="panel">
              <h3>{t.workspaceDocuments}</h3>
              <p className="muted">{t.documentsNote}</p>
              <form
                className="inline-form"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const query = new FormData(event.currentTarget).get("q");
                  setSearchHits(await api.get<Citation[]>(`/documents/search?q=${encodeURIComponent(String(query))}`));
                }}
              >
                <input name="q" placeholder={t.searchPlaceholder} required minLength={2} />
                <button>{t.hybridSearch}</button>
              </form>
              {searchHits.map((hit) => (
                <article className="citation" key={hit.chunk_id}>
                  <strong>{hit.document_title}</strong>
                  <p>{hit.content}</p>
                  <small>{t.score} {hit.score.toFixed(3)} · {t.vector} {hit.vector_score.toFixed(3)} · {t.lexical} {hit.lexical_score.toFixed(3)}</small>
                </article>
              ))}
              <div className="list">
                {documents.map((document) => (
                  <div className="list-item static" key={document.id}>
                    <strong>{document.title}</strong>
                    <small>{document.source} · {document.chunk_count} {t.chunks}</small>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}

        {view === "rules" && (
          <div className="two-column">
            <RuleForm t={t} api={api} onCreated={refresh} />
            <section className="panel">
              <h3>{t.currentRules}</h3>
              {!rules.length && <p className="muted">{t.noRules}</p>}
              {rules.map((rule) => (
                <div className="list-item static" key={rule.id}>
                  <strong>{rule.name}</strong>
                  <small>
                    {rule.trigger_category ? label(t.categories, rule.trigger_category) : t.anyCategory} · {rule.trigger_keyword || t.anyKeyword} → {label(t.ruleActions, rule.action_type)}
                    {rule.action_value ? ` (${rule.action_value})` : ""}
                  </small>
                  <button className="danger" onClick={async () => { await api.delete(`/rules/${rule.id}`); await refresh(); }}>{t.delete}</button>
                </div>
              ))}
            </section>
          </div>
        )}

        {view === "audit" && (
          <section className="panel">
            {!audit.length && <p className="muted">{t.noAudit}</p>}
            <div className="list">
              {audit.map((event) => (
                <div className="list-item static" key={event.id}>
                  <strong>{event.event_type}</strong>
                  <small>{event.actor_type} · {event.entity_type} · {new Date(event.created_at).toLocaleString(language === "ar" ? "ar-EG" : "en-GB")}</small>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <article className="metric">
      <strong>{value}</strong>
      <span>{label}</span>
    </article>
  );
}

function AuthScreen({ t, language, onLanguageChange, onAuth }: { t: Dictionary; language: Language; onLanguageChange: (language: Language) => void; onAuth: (auth: AuthResponse) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const auth = await publicRequest<AuthResponse>(mode === "login" ? "/auth/login" : "/auth/register", data);
      onAuth(auth);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.authError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <LanguageToggle language={language} onChange={onLanguageChange} />
        <span className="brand-mark large">و</span>
        <h1>Wasl Ops</h1>
        <p>{t.authDescription}</p>
        <p className="notice">{t.fictionalDemo}</p>
        <form onSubmit={submit}>
          {mode === "register" && (
            <>
              <label>{t.name}<input name="full_name" required /></label>
              <label>{t.workspaceName}<input name="workspace_name" required /></label>
            </>
          )}
          <label>{t.email}<input name="email" type="email" required defaultValue="demo@wasl.local" /></label>
          <label>{t.password}<input name="password" type="password" required minLength={8} defaultValue="demo12345" /></label>
          {error && <p className="error">{error}</p>}
          <button disabled={busy}>{busy ? t.working : mode === "login" ? t.login : t.createWorkspace}</button>
        </form>
        <button className="ghost" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? t.createAccount : t.haveAccount}
        </button>
        <small>{t.demoCredentials}</small>
      </section>
    </main>
  );
}

function NewRequestForm({
  t,
  api,
  onCreated,
  onRun,
}: {
  t: Dictionary;
  api: ApiClient;
  onCreated: (request: IncomingRequest) => Promise<void>;
  onRun: (requestId: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <section className="panel">
      <h3>{t.newRequest}</h3>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          const form = event.currentTarget;
          const data = Object.fromEntries(new FormData(form));
          const request = await api.post<IncomingRequest>("/requests", data);
          form.reset();
          await onCreated(request);
          await onRun(request.id);
          setBusy(false);
        }}
      >
        <div className="form-grid">
          <label>{t.senderName}<input name="sender_name" /></label>
          <label>{t.senderEmail}<input name="sender_email" type="email" /></label>
          <label>{t.channel}
            <select name="channel" defaultValue="email">
              <option value="email">{t.channels.email}</option>
              <option value="message">{t.channels.message}</option>
              <option value="form">{t.channels.form}</option>
              <option value="manual">{t.channels.manual}</option>
            </select>
          </label>
          <label>{t.subject}<input name="subject" required /></label>
        </div>
        <label>{t.requestBody}<textarea name="body" required rows={5} placeholder={t.requestPlaceholder} /></label>
        <button disabled={busy}>{busy ? t.agentWorking : t.sendAndRun}</button>
      </form>
    </section>
  );
}

function DocumentForm({ t, api, onCreated }: { t: Dictionary; api: ApiClient; onCreated: () => Promise<void> }) {
  return (
    <section className="panel">
      <h3>{t.addDocument}</h3>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          await api.post("/documents", Object.fromEntries(new FormData(form)));
          form.reset();
          await onCreated();
        }}
      >
        <label>{t.title}<input name="title" required /></label>
        <label>{t.source}<input name="source" defaultValue="manual" /></label>
        <label>{t.content}<textarea name="content" required rows={10} placeholder={t.documentPlaceholder} /></label>
        <button>{t.indexDocument}</button>
      </form>
    </section>
  );
}

function RuleForm({ t, api, onCreated }: { t: Dictionary; api: ApiClient; onCreated: () => Promise<void> }) {
  return (
    <section className="panel">
      <h3>{t.newRule}</h3>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = Object.fromEntries(new FormData(form));
          await api.post("/rules", { ...data, enabled: true });
          form.reset();
          await onCreated();
        }}
      >
        <label>{t.ruleName}<input name="name" required /></label>
        <label>{t.category}
          <select name="trigger_category" defaultValue="">
            <option value="">{t.anyCategory}</option>
            {categoryValues.map((value) => <option key={value} value={value}>{label(t.categories, value)}</option>)}
          </select>
        </label>
        <label>{t.keyword}<input name="trigger_keyword" placeholder={t.keywordPlaceholder} /></label>
        <label>{t.action}
          <select name="action_type" defaultValue="require_approval">
            <option value="require_approval">{t.ruleActions.require_approval}</option>
            <option value="set_priority">{t.ruleActions.set_priority}</option>
            <option value="create_task">{t.ruleActions.create_task}</option>
            <option value="draft_reply">{t.ruleActions.draft_reply}</option>
          </select>
        </label>
        <label>{t.actionValue}<input name="action_value" placeholder={t.actionValuePlaceholder} /></label>
        <button>{t.saveRule}</button>
      </form>
    </section>
  );
}
