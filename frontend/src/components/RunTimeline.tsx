import { label, type Dictionary } from "../lib/i18n";
import type { AgentRun, Citation } from "../lib/types";

function CitationList({ citations, t }: { citations: Citation[]; t: Dictionary }) {
  if (!citations.length) return <p className="muted">{t.timeline.noCitations}</p>;
  return (
    <div className="citation-list">
      {citations.map((citation) => (
        <article className="citation" key={citation.chunk_id}>
          <div className="citation-head">
            <strong>{citation.document_title}</strong>
            <span className="badge">{t.timeline.score} {citation.score.toFixed(3)}</span>
          </div>
          <p>{citation.content}</p>
          <small>
            {t.timeline.chunk} {citation.chunk_id.slice(0, 8)} · {t.vector} {citation.vector_score.toFixed(3)} · {t.lexical}{" "}
            {citation.lexical_score.toFixed(3)} · {citation.embedding_provider}
          </small>
        </article>
      ))}
    </div>
  );
}

export function RunTimeline({ run, t }: { run: AgentRun; t: Dictionary }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h3>{t.timeline.title}</h3>
          <p className="muted">{t.timeline.provider}: {run.provider} · {t.timeline.attempts}: {run.attempts}</p>
        </div>
        <span className={`status status-${run.status}`}>{label(t.statuses, run.status)}</span>
      </div>
      {run.summary && <p className="summary">{run.summary}</p>}
      {run.error && <p className="error">{run.error}</p>}
      <ol className="timeline">
        {run.steps.map((step) => {
          const citations = (step.output_data.citations ?? []) as Citation[];
          const actions = (step.output_data.actions ?? []) as Array<Record<string, unknown>>;
          return (
            <li key={step.id}>
              <div className="timeline-dot">{step.sequence}</div>
              <div className="timeline-body">
                <div className="row-between">
                  <strong>{step.title}</strong>
                  <span className="badge">{label(t.timeline.kinds, step.kind)}</span>
                </div>
                {typeof step.output_data.decision_summary === "string" && (
                  <p className="muted">{step.output_data.decision_summary}</p>
                )}
                {step.kind === "classify" && (
                  <div className="chips">
                    <span>{t.timeline.category}: {label(t.categories, String(step.output_data.category))}</span>
                    <span>{t.timeline.confidence}: {Math.round(Number(step.output_data.confidence) * 100)}%</span>
                    <span>{t.timeline.urgency}: {Math.round(Number(step.output_data.urgency_score) * 100)}%</span>
                    <span>{t.timeline.language}: {label(t.languages, String(step.output_data.language))}</span>
                    <span>{t.timeline.sentiment}: {label(t.sentiments, String(step.output_data.sentiment))}</span>
                  </div>
                )}
                {citations.length > 0 && <CitationList citations={citations} t={t} />}
                {actions.length > 0 && (
                  <ul className="action-list">
                    {actions.map((action, index) => (
                      <li key={`${String(action.tool)}-${index}`}>
                        <code>{String(action.tool)}</code><span dir="auto">{String(action.title)}</span>
                        {action.requires_approval ? ` · ${t.timeline.requiresApproval}` : ` · ${t.timeline.internal}`}
                      </li>
                    ))}
                  </ul>
                )}
                <details>
                  <summary>{t.timeline.structured}</summary>
                  <pre>{JSON.stringify({ input: step.input_data, output: step.output_data }, null, 2)}</pre>
                </details>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
