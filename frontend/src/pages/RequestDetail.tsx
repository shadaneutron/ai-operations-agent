import { useEffect, useMemo, useState } from "react";

import { ApprovalCard } from "../components/ApprovalCard";
import {
  CategoryChip,
  Chip,
  LanguageChip,
  PriorityChip,
  StatusChip,
} from "../components/Chips";
import { CitationCard } from "../components/CitationCard";
import { plannedActions, RunTimeline, runCitations } from "../components/RunTimeline";
import { EmptyState, ErrorState, InlineError, Loading } from "../components/States";
import { displayValue, formatDateTime, formatPercent } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { label } from "../lib/i18n";
import type { PageProps } from "../lib/props";
import type { AgentRun, Approval } from "../lib/types";

const ACTIVE_RUN_STATUSES = new Set(["queued", "running"]);

export function RequestDetailPage({
  api,
  t,
  lang,
  requestId,
  onBack,
  onApprovalsChanged,
}: PageProps & {
  requestId: string;
  onBack: () => void;
  onApprovalsChanged: () => void;
}) {
  const request = useLoad(() => api.getRequest(requestId), [api, requestId]);
  // There is no per-request runs endpoint; /runs returns the workspace's
  // runs newest-first, so filter client-side.
  const runs = useLoad(
    async () => (await api.listRuns()).filter((run) => run.request_id === requestId),
    [api, requestId],
  );

  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const runList = runs.data ?? [];
  const run: AgentRun | null =
    runList.find((item) => item.id === selectedRunId) ?? runList[0] ?? null;
  const runActive = run !== null && ACTIVE_RUN_STATUSES.has(run.status);

  // Poll while a run is queued/running (the worker is a separate process).
  useEffect(() => {
    if (!runActive) return;
    const timer = window.setInterval(() => {
      runs.reload();
      request.reload();
    }, 2500);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runActive, run?.id]);

  const citations = useMemo(() => (run ? runCitations(run) : []), [run]);
  const actions = useMemo(() => (run ? plannedActions(run) : []), [run]);
  const draftApprovals = (run?.approvals ?? []).filter(
    (approval) => approval.tool_name === "draft_reply",
  );
  const otherApprovals = (run?.approvals ?? []).filter(
    (approval) => approval.tool_name !== "draft_reply",
  );

  async function startRun() {
    setStarting(true);
    setActionError(null);
    try {
      const queued = await api.queueRun(requestId);
      setSelectedRunId(queued.id);
      // Process inline as a fallback so the demo works without the
      // worker process; if this fails the run stays queued and the
      // polling above picks it up when a worker handles it.
      try {
        await api.processRun(queued.id);
      } catch {
        /* queued state is shown with a manual refresh */
      }
      runs.reload();
      request.reload();
      onApprovalsChanged();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : String(err));
    } finally {
      setStarting(false);
    }
  }

  async function decide(approval: Approval, approved: boolean) {
    await api.decideApproval(approval.id, approved);
    runs.reload();
    request.reload();
    onApprovalsChanged();
  }

  if (request.loading && !request.data) {
    return (
      <div className="page">
        <Loading t={t} />
      </div>
    );
  }
  if (request.error || !request.data) {
    return (
      <div className="page">
        <button type="button" className="btn btn-ghost" onClick={onBack}>
          ← {t.detail.backToInbox}
        </button>
        <ErrorState
          t={t}
          message={request.error ?? t.common.unknown}
          onRetry={request.reload}
        />
      </div>
    );
  }

  const item = request.data;
  const entities = Object.entries(item.entities ?? {});

  return (
    <div className="page">
      <button type="button" className="btn btn-ghost back-button" onClick={onBack}>
        ← {t.detail.backToInbox}
      </button>

      <header className="page-head">
        <div>
          <h1>{item.subject}</h1>
          <p className="muted">
            {t.detail.sender}: {item.sender_name || "—"}
            {item.sender_email ? (
              <>
                {" · "}
                <span dir="ltr">{item.sender_email}</span>
              </>
            ) : null}
            {" · "}
            {formatDateTime(item.created_at, lang)}
          </p>
          <div className="chip-row">
            <StatusChip status={item.status} t={t} />
            <CategoryChip category={item.category} t={t} />
            <PriorityChip priority={item.priority} t={t} />
            <LanguageChip language={item.language} t={t} />
            <Chip>{label(t.labels.channel, item.channel)}</Chip>
          </div>
        </div>
        <div className="head-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={starting || runActive}
            onClick={() => void startRun()}
          >
            {runActive
              ? t.detail.running
              : run
                ? t.detail.rerunAgent
                : t.detail.runAgent}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              runs.reload();
              request.reload();
            }}
          >
            {t.common.refresh}
          </button>
        </div>
      </header>

      <InlineError message={actionError} />
      {run?.status === "queued" && <p className="notice">{t.detail.queuedNote}</p>}

      <div className="detail-grid">
        <div className="detail-main">
          <section className="card">
            <h2>{t.detail.originalMessage}</h2>
            <div className="message-body">{item.body}</div>
          </section>

          {runs.loading && !runs.data ? (
            <Loading t={t} />
          ) : runs.error ? (
            <ErrorState t={t} message={runs.error} onRetry={runs.reload} />
          ) : !run ? (
            <EmptyState title={t.detail.noRunTitle} body={t.detail.noRunBody} />
          ) : (
            <>
              <section className="card">
                <div className="card-head">
                  <h2>{t.detail.timeline}</h2>
                  <StatusChip status={run.status} t={t} />
                </div>
                {run.summary && (
                  <p>
                    <strong>{t.detail.runSummary}:</strong> {run.summary}
                  </p>
                )}
                {run.error && (
                  <p className="inline-error">
                    {t.detail.runFailed}: {run.error}
                  </p>
                )}
                <p className="muted small">
                  {t.detail.provider}: <span dir="ltr">{run.provider}</span> ·{" "}
                  {t.detail.attempts}: {run.attempts} ·{" "}
                  {formatDateTime(run.created_at, lang)}
                </p>
                <RunTimeline run={run} t={t} />
              </section>

              <section className="card">
                <h2>{t.detail.citations}</h2>
                <p className="muted small">{t.detail.citationsHint}</p>
                {citations.length === 0 ? (
                  <p className="muted">{t.detail.noCitations}</p>
                ) : (
                  <div className="citation-list">
                    {citations.map((citation, index) => (
                      <CitationCard
                        key={citation.chunk_id ?? index}
                        citation={citation}
                        t={t}
                      />
                    ))}
                  </div>
                )}
              </section>

              {actions.length > 0 && (
                <section className="card">
                  <h2>{t.detail.plannedActions}</h2>
                  <ul className="action-list">
                    {actions.map((action, index) => {
                      const approval = run.approvals.find(
                        (item2) => item2.tool_name === action.tool,
                      );
                      return (
                        <li key={`${action.tool}-${index}`} className="action-row">
                          <div>
                            <strong>{action.title || label(t.labels.tool, action.tool)}</strong>
                            {action.reason && <p className="muted small">{action.reason}</p>}
                          </div>
                          {approval ? (
                            <StatusChip status={approval.status} t={t} />
                          ) : action.requiresApproval ? (
                            <Chip tone="brick">{t.common.pending}</Chip>
                          ) : (
                            <Chip tone="teal">{label(t.labels.status, "completed")}</Chip>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                </section>
              )}

              {draftApprovals.length > 0 && (
                <section>
                  <h2 className="section-title">{t.detail.replyDraft}</h2>
                  {draftApprovals.map((approval) => (
                    <ApprovalCard
                      key={approval.id}
                      approval={approval}
                      t={t}
                      lang={lang}
                      onDecide={decide}
                    />
                  ))}
                </section>
              )}

              {otherApprovals.length > 0 && (
                <section>
                  <h2 className="section-title">{t.nav.approvals}</h2>
                  {otherApprovals.map((approval) => (
                    <ApprovalCard
                      key={approval.id}
                      approval={approval}
                      t={t}
                      lang={lang}
                      onDecide={decide}
                    />
                  ))}
                </section>
              )}
            </>
          )}
        </div>

        <aside className="detail-aside">
          <section className="card">
            <h2>{t.detail.classification}</h2>
            <dl className="meta-list">
              <div>
                <dt>{t.detail.category}</dt>
                <dd>
                  <CategoryChip category={item.category} t={t} />
                </dd>
              </div>
              <div>
                <dt>{t.detail.confidence}</dt>
                <dd>
                  <span className="confidence">
                    <span
                      className="confidence-bar"
                      style={{ inlineSize: `${Math.round(item.confidence * 100)}%` }}
                    />
                  </span>
                  {formatPercent(item.confidence)}
                </dd>
              </div>
              <div>
                <dt>{t.detail.priority}</dt>
                <dd>{label(t.labels.priority, item.priority)}</dd>
              </div>
              <div>
                <dt>{t.detail.sentiment}</dt>
                <dd>{label(t.labels.sentiment, item.sentiment)}</dd>
              </div>
              <div>
                <dt>{t.detail.language}</dt>
                <dd>{label(t.labels.language, item.language)}</dd>
              </div>
              <div>
                <dt>{t.detail.urgency}</dt>
                <dd>{formatPercent(item.urgency_score)}</dd>
              </div>
              <div>
                <dt>{t.detail.channel}</dt>
                <dd>{label(t.labels.channel, item.channel)}</dd>
              </div>
            </dl>
          </section>

          <section className="card">
            <h2>{t.detail.entities}</h2>
            {entities.length === 0 ? (
              <p className="muted small">{t.detail.noEntities}</p>
            ) : (
              <dl className="meta-list">
                {entities.map(([key, value]) => (
                  <div key={key}>
                    <dt dir="auto">{key}</dt>
                    <dd dir="auto">{displayValue(value)}</dd>
                  </div>
                ))}
              </dl>
            )}
          </section>

          {runList.length > 1 && (
            <section className="card">
              <h2>{t.detail.previousRuns}</h2>
              <ul className="run-list">
                {runList.map((item2, index) => (
                  <li key={item2.id}>
                    <button
                      type="button"
                      className={`run-row${run?.id === item2.id ? " run-row-active" : ""}`}
                      onClick={() => setSelectedRunId(item2.id)}
                    >
                      <span>
                        {index === 0 ? t.detail.latestRun : `#${runList.length - index}`} ·{" "}
                        {formatDateTime(item2.created_at, lang)}
                      </span>
                      <StatusChip status={item2.status} t={t} />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}
