import { useMemo, useState, type FormEvent } from "react";

import {
  CategoryChip,
  LanguageChip,
  PriorityChip,
  StatusChip,
} from "../components/Chips";
import { StatRow, type Stat } from "../components/StatRow";
import { EmptyState, ErrorState, InlineError, Loading } from "../components/States";
import { formatDateTime } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { label } from "../lib/i18n";
import type { PageProps } from "../lib/props";
import type { Channel, NewRequest } from "../lib/types";

// Example telecom requests. They only fill the form inputs;
// results always come from the API after a real submission.
const EXAMPLES: { title: string; request: NewRequest }[] = [
  {
    title: "استرجاع منتج من المتجر الإلكتروني",
    request: {
      channel: "email",
      sender_name: "منى أحمد",
      sender_email: "mona@example.com",
      subject: "استرجاع سماعة اشتريتها من متجر فودافون الإلكتروني",
      body: "اشتريت سماعة من المتجر الإلكتروني من ٥ أيام ووصلتني، لكن الصوت فيه مشكلة. عايزة أرجّعها وأسترد المبلغ. إيه شروط الاسترجاع والمدة المسموحة، وأبدأ الإجراء منين؟",
    },
  },
  {
    title: "بطء الإنترنت المنزلي ADSL",
    request: {
      channel: "message",
      sender_name: "عمر سامي",
      sender_email: "omar@example.com",
      subject: "سرعة ADSL بطيئة جدًا من امبارح",
      body: "الإنترنت المنزلي ADSL بقى بطيء جدًا من امبارح والسرعة أقل بكتير من الباقة المشترك فيها. جربت إعادة تشغيل الراوتر ومفيش تحسن. أعمل إيه عشان أفحص الخط وأتابع المشكلة؟",
    },
  },
  {
    title: "مشكلة تحويل فودافون كاش",
    request: {
      channel: "form",
      sender_name: "سارة محمود",
      sender_email: "sara@example.com",
      subject: "تحويل فودافون كاش اتخصم وموصلش",
      body: "حوّلت مبلغ من محفظة فودافون كاش لرقم تاني، اتخصم من رصيدي لكن المبلغ موصلش للطرف التاني. إزاي أتابع حالة التحويل وأسترجع المبلغ لو العملية فشلت؟",
    },
  },
];

const EMPTY_FORM: NewRequest = {
  channel: "email",
  sender_name: "",
  sender_email: "",
  subject: "",
  body: "",
};

export function InboxPage({
  api,
  t,
  lang,
  onOpenRequest,
}: PageProps & { onOpenRequest: (requestId: string) => void }) {
  const metrics = useLoad(() => api.metrics(), [api]);
  const requests = useLoad(() => api.listRequests(), [api]);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<NewRequest>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const all = requests.data ?? [];
  const statuses = useMemo(() => [...new Set(all.map((r) => r.status))], [all]);
  const categories = useMemo(() => [...new Set(all.map((r) => r.category))], [all]);

  const visible = all.filter((request) => {
    if (statusFilter && request.status !== statusFilter) return false;
    if (categoryFilter && request.category !== categoryFilter) return false;
    if (search.trim()) {
      const haystack =
        `${request.subject} ${request.body} ${request.sender_name} ${request.sender_email}`.toLowerCase();
      if (!haystack.includes(search.trim().toLowerCase())) return false;
    }
    return true;
  });

  const stats: Stat[] = metrics.data
    ? [
        { label: t.stats.requestsTotal, value: metrics.data.requests_total },
        { label: t.stats.approvalsPending, value: metrics.data.approvals_pending },
        { label: t.stats.tasksOpen, value: metrics.data.tasks_open },
        {
          label: t.stats.documentsTotal,
          value: metrics.data.documents_total,
          hint:
            metrics.data.documents_chunks !== undefined
              ? `${metrics.data.documents_chunks.toLocaleString()} ${t.knowledge.chunks}`
              : undefined,
        },
        { label: t.stats.runsWaiting, value: metrics.data.runs_waiting_approval },
      ]
    : [];

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      const created = await api.createRequest(form);
      onOpenRequest(created.id);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.inbox.title}</h1>
          <p className="muted">{t.inbox.subtitle}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setFormOpen((open) => !open)}
        >
          {t.inbox.newRequest}
        </button>
      </header>

      {metrics.error ? (
        <ErrorState t={t} message={metrics.error} onRetry={metrics.reload} />
      ) : metrics.loading && !metrics.data ? (
        <Loading t={t} />
      ) : (
        <StatRow stats={stats} />
      )}

      {formOpen && (
        <section className="card">
          <h2>{t.inbox.newRequest}</h2>
          <p className="muted small">{t.inbox.examplesTitle}</p>
          <div className="example-row">
            {EXAMPLES.map((example) => (
              <button
                key={example.title}
                type="button"
                className="btn btn-secondary btn-small"
                onClick={() => setForm(example.request)}
              >
                {example.title}
              </button>
            ))}
          </div>
          <form className="form form-grid" onSubmit={submit}>
            <label className="field field-wide">
              <span>{t.inbox.form.subject}</span>
              <input
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
                required
                minLength={2}
                maxLength={240}
              />
            </label>
            <label className="field field-wide">
              <span>{t.inbox.form.body}</span>
              <textarea
                value={form.body}
                onChange={(e) => setForm({ ...form, body: e.target.value })}
                required
                minLength={2}
                rows={5}
              />
            </label>
            <label className="field">
              <span>{t.inbox.form.senderName}</span>
              <input
                value={form.sender_name}
                onChange={(e) => setForm({ ...form, sender_name: e.target.value })}
                maxLength={160}
              />
            </label>
            <label className="field">
              <span>{t.inbox.form.senderEmail}</span>
              <input
                type="email"
                dir="ltr"
                value={form.sender_email}
                onChange={(e) => setForm({ ...form, sender_email: e.target.value })}
                maxLength={320}
              />
            </label>
            <label className="field">
              <span>{t.inbox.form.channel}</span>
              <select
                value={form.channel}
                onChange={(e) => setForm({ ...form, channel: e.target.value as Channel })}
              >
                {(["email", "message", "form", "manual"] as Channel[]).map((channel) => (
                  <option key={channel} value={channel}>
                    {label(t.labels.channel, channel)}
                  </option>
                ))}
              </select>
            </label>
            <div className="form-actions field-wide">
              <InlineError message={formError} />
              <p className="muted small">{t.inbox.form.hint}</p>
              <div className="button-row">
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {t.inbox.form.submit}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => setFormOpen(false)}
                >
                  {t.common.cancel}
                </button>
              </div>
            </div>
          </form>
        </section>
      )}

      <section className="card">
        <div className="filter-row">
          <input
            className="search-input"
            type="search"
            placeholder={t.inbox.searchPlaceholder}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label={t.common.search}
          />
          <label className="filter-field">
            <span>{t.inbox.filterStatus}</span>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">{t.common.all}</option>
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {label(t.labels.status, status)}
                </option>
              ))}
            </select>
          </label>
          <label className="filter-field">
            <span>{t.inbox.filterCategory}</span>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="">{t.common.all}</option>
              {categories.map((category) => (
                <option key={category} value={category}>
                  {label(t.labels.category, category)}
                </option>
              ))}
            </select>
          </label>
        </div>

        {requests.loading && !requests.data ? (
          <Loading t={t} />
        ) : requests.error ? (
          <ErrorState t={t} message={requests.error} onRetry={requests.reload} />
        ) : all.length === 0 ? (
          <EmptyState title={t.inbox.emptyTitle} body={t.inbox.emptyBody} />
        ) : visible.length === 0 ? (
          <EmptyState title={t.inbox.noMatchTitle} body={t.inbox.noMatchBody} />
        ) : (
          <ul className="request-list">
            {visible.map((request) => (
              <li key={request.id}>
                <button
                  type="button"
                  className="request-row"
                  onClick={() => onOpenRequest(request.id)}
                >
                  <span className="request-main">
                    <strong>{request.subject}</strong>
                    <span className="muted small">
                      {t.inbox.from}: {request.sender_name || request.sender_email || "—"} ·{" "}
                      {formatDateTime(request.created_at, lang)}
                    </span>
                    <span className="request-excerpt">{request.body}</span>
                  </span>
                  <span className="chip-row">
                    <StatusChip status={request.status} t={t} />
                    <CategoryChip category={request.category} t={t} />
                    <PriorityChip priority={request.priority} t={t} />
                    <LanguageChip language={request.language} t={t} />
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
