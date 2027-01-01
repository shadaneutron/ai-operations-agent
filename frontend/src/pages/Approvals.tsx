import { ApprovalCard } from "../components/ApprovalCard";
import { EmptyState, ErrorState, Loading } from "../components/States";
import { useLoad } from "../lib/hooks";
import type { PageProps } from "../lib/props";
import type { Approval } from "../lib/types";

export function ApprovalsPage({
  api,
  t,
  lang,
  onOpenRequest,
  onApprovalsChanged,
}: PageProps & {
  onOpenRequest: (requestId: string) => void;
  onApprovalsChanged: () => void;
}) {
  const approvals = useLoad(() => api.listApprovals(), [api]);
  const all = approvals.data ?? [];
  const pending = all.filter((approval) => approval.status === "pending");
  const decided = all.filter((approval) => approval.status !== "pending");

  async function decide(approval: Approval, approved: boolean) {
    const updated = await api.decideApproval(approval.id, approved);
    approvals.setData((current) =>
      (current ?? []).map((item) => (item.id === updated.id ? updated : item)),
    );
    onApprovalsChanged();
  }

  // Approvals carry only run_id; resolve the linked request on demand.
  async function openLinkedRequest(approval: Approval) {
    const run = await api.getRun(approval.run_id);
    onOpenRequest(run.request_id);
  }

  function card(approval: Approval) {
    return (
      <ApprovalCard
        key={approval.id}
        approval={approval}
        t={t}
        lang={lang}
        onDecide={decide}
        footer={
          <button
            type="button"
            className="btn btn-ghost btn-small"
            onClick={() => void openLinkedRequest(approval)}
          >
            {t.approvals.viewRequest}
          </button>
        }
      />
    );
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.approvals.title}</h1>
          <p className="muted">{t.approvals.subtitle}</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={approvals.reload}>
          {t.common.refresh}
        </button>
      </header>

      {approvals.loading && !approvals.data ? (
        <Loading t={t} />
      ) : approvals.error ? (
        <ErrorState t={t} message={approvals.error} onRetry={approvals.reload} />
      ) : (
        <>
          <h2 className="section-title">
            {t.approvals.pendingTitle} ({pending.length})
          </h2>
          {pending.length === 0 ? (
            <EmptyState title={t.approvals.emptyTitle} body={t.approvals.emptyBody} />
          ) : (
            pending.map(card)
          )}

          <h2 className="section-title">{t.approvals.historyTitle}</h2>
          {decided.length === 0 ? (
            <p className="muted">{t.approvals.emptyHistory}</p>
          ) : (
            decided.map(card)
          )}
        </>
      )}
    </div>
  );
}
