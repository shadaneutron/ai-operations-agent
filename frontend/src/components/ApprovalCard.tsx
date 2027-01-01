import { useState } from "react";

import { displayValue, formatDateTime } from "../lib/format";
import { label, type Lang, type Strings } from "../lib/i18n";
import type { Approval, Citation } from "../lib/types";
import { Chip, StatusChip } from "./Chips";
import { CitationCard } from "./CitationCard";
import { InlineError } from "./States";

function payloadString(approval: Approval, key: string): string | null {
  const value = approval.payload?.[key];
  return typeof value === "string" && value ? value : null;
}

function payloadCitations(approval: Approval): Citation[] {
  const raw = approval.payload?.citations;
  if (!Array.isArray(raw)) return [];
  return raw.filter(
    (item): item is Citation => !!item && typeof item === "object",
  );
}

/**
 * One approval: the proposed action (usually a reply draft) with
 * approve/reject while pending, and the recorded result afterwards.
 */
export function ApprovalCard({
  approval,
  t,
  lang,
  onDecide,
  footer,
}: {
  approval: Approval;
  t: Strings;
  lang: Lang;
  onDecide?: (approval: Approval, approved: boolean) => Promise<void>;
  footer?: React.ReactNode;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const body = payloadString(approval, "body");
  const recipient = payloadString(approval, "recipient");
  const subject = payloadString(approval, "subject");
  const citations = payloadCitations(approval);
  const resultEntries = Object.entries(approval.result ?? {}).filter(
    ([, value]) => value !== null && value !== undefined && value !== "",
  );

  async function decide(approved: boolean) {
    if (!onDecide) return;
    setBusy(true);
    setError(null);
    try {
      await onDecide(approval, approved);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="card approval-card">
      <header className="card-head">
        <div>
          <h3>{approval.title}</h3>
          <p className="muted small">
            {label(t.labels.tool, approval.tool_name)} ·{" "}
            {formatDateTime(approval.created_at, lang)}
          </p>
        </div>
        <StatusChip status={approval.status} t={t} />
      </header>

      {(recipient || subject) && (
        <dl className="meta-list">
          {recipient && (
            <div>
              <dt>{t.detail.recipient}</dt>
              <dd dir="auto">{recipient}</dd>
            </div>
          )}
          {subject && (
            <div>
              <dt>{t.detail.draftSubject}</dt>
              <dd>{subject}</dd>
            </div>
          )}
        </dl>
      )}

      {body && <div className="draft-body">{body}</div>}

      {citations.length > 0 && (
        <div className="citation-list">
          {citations.map((citation, index) => (
            <CitationCard key={citation.chunk_id ?? index} citation={citation} t={t} />
          ))}
        </div>
      )}

      {approval.status !== "pending" && resultEntries.length > 0 && (
        <p className="muted small">
          {t.approvals.result}:{" "}
          {resultEntries.map(([key, value]) => `${key}: ${displayValue(value)}`).join(" · ")}
        </p>
      )}

      <InlineError message={error} />

      <footer className="card-foot">
        {approval.status === "pending" && onDecide ? (
          <>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => void decide(true)}
            >
              {t.common.approve}
            </button>
            <button
              type="button"
              className="btn btn-danger-outline"
              disabled={busy}
              onClick={() => void decide(false)}
            >
              {t.common.reject}
            </button>
          </>
        ) : (
          <Chip tone="slate">{label(t.labels.status, approval.status)}</Chip>
        )}
        {footer}
      </footer>
    </article>
  );
}
