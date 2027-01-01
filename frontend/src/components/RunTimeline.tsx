import { displayValue } from "../lib/format";
import { label, type Strings } from "../lib/i18n";
import type { AgentRun, Citation, RunStep } from "../lib/types";
import { Chip, StatusChip } from "./Chips";

/** Citations embedded in the retrieval step(s) of a run. */
export function runCitations(run: AgentRun): Citation[] {
  const citations: Citation[] = [];
  for (const step of run.steps) {
    const raw = step.output_data?.citations;
    if (Array.isArray(raw)) {
      for (const item of raw) {
        if (item && typeof item === "object") citations.push(item as Citation);
      }
    }
  }
  return citations;
}

export interface PlannedAction {
  tool: string;
  title: string;
  requiresApproval: boolean;
  reason: string;
}

/** Actions from the plan step's output_data.actions. */
export function plannedActions(run: AgentRun): PlannedAction[] {
  for (const step of run.steps) {
    const raw = step.output_data?.actions;
    if (Array.isArray(raw)) {
      return raw
        .filter((item): item is Record<string, unknown> => !!item && typeof item === "object")
        .map((item) => ({
          tool: String(item.tool ?? item.tool_name ?? ""),
          title: String(item.title ?? ""),
          requiresApproval: Boolean(item.requires_approval),
          reason: String(item.reason ?? ""),
        }));
    }
  }
  return [];
}

function stepSummary(step: RunStep): string | null {
  const summary = step.output_data?.decision_summary;
  return typeof summary === "string" && summary ? summary : null;
}

function matchedTerms(step: RunStep): string[] {
  const terms = step.output_data?.matched_terms;
  return Array.isArray(terms) ? terms.map(String).filter(Boolean) : [];
}

/** Vertical timeline of agent steps: kind, title, status, decision summary. */
export function RunTimeline({ run, t }: { run: AgentRun; t: Strings }) {
  const steps = [...run.steps].sort((a, b) => a.sequence - b.sequence);
  return (
    <ol className="timeline">
      {steps.map((step) => {
        const summary = stepSummary(step);
        const terms = matchedTerms(step);
        const citationCount = Array.isArray(step.output_data?.citations)
          ? step.output_data.citations.length
          : null;
        return (
          <li key={step.id} className="timeline-step">
            <span className="timeline-dot" aria-hidden="true" />
            <div className="timeline-body">
              <div className="timeline-head">
                <strong>{step.title}</strong>
                <Chip tone="slate">{label(t.labels.stepKind, step.kind)}</Chip>
                <StatusChip status={step.status} t={t} />
              </div>
              {summary && <p className="muted timeline-summary">{summary}</p>}
              {terms.length > 0 && (
                <p className="timeline-terms">
                  {terms.map((term) => (
                    <Chip key={term}>{term}</Chip>
                  ))}
                </p>
              )}
              {citationCount !== null && (
                <p className="muted">
                  {t.detail.citations}: {displayValue(citationCount)}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
