import { useMemo, useState, type FormEvent } from "react";

import { Chip, PriorityChip, StatusChip } from "../components/Chips";
import { EmptyState, ErrorState, InlineError, Loading } from "../components/States";
import { formatDate } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { label } from "../lib/i18n";
import type { PageProps } from "../lib/props";
import type { Task } from "../lib/types";

const TASK_STATUSES = ["open", "in_progress", "done", "cancelled"];
const PRIORITIES = ["low", "normal", "high", "urgent"];

export function TasksPage({
  api,
  t,
  lang,
  onOpenRequest,
}: PageProps & { onOpenRequest: (requestId: string) => void }) {
  const tasks = useLoad(() => api.listTasks(), [api]);
  // For showing the linked request's subject next to agent tasks.
  const requests = useLoad(() => api.listRequests(), [api]);

  const [formOpen, setFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("normal");
  const [dueAt, setDueAt] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);

  const subjectById = useMemo(() => {
    const map = new Map<string, string>();
    for (const request of requests.data ?? []) map.set(request.id, request.subject);
    return map;
  }, [requests.data]);

  async function changeStatus(task: Task, status: string) {
    setRowError(null);
    try {
      const updated = await api.patchTask(task.id, { status });
      tasks.setData((current) =>
        (current ?? []).map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch (err) {
      setRowError(err instanceof Error ? err.message : String(err));
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const created = await api.createTask({
        title,
        description,
        priority,
        due_at: dueAt ? new Date(dueAt).toISOString() : null,
      });
      tasks.setData((current) => [created, ...(current ?? [])]);
      setTitle("");
      setDescription("");
      setDueAt("");
      setFormOpen(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const list = tasks.data ?? [];
  const now = Date.now();

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.tasks.title}</h1>
          <p className="muted">{t.tasks.subtitle}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setFormOpen((open) => !open)}
        >
          {t.tasks.newTask}
        </button>
      </header>

      {formOpen && (
        <section className="card">
          <h2>{t.tasks.newTask}</h2>
          <form className="form form-grid" onSubmit={submit}>
            <label className="field field-wide">
              <span>{t.tasks.taskTitle}</span>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
                minLength={2}
                maxLength={240}
              />
            </label>
            <label className="field field-wide">
              <span>{t.tasks.description}</span>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={3}
              />
            </label>
            <label className="field">
              <span>{t.tasks.priority}</span>
              <select value={priority} onChange={(e) => setPriority(e.target.value)}>
                {PRIORITIES.map((value) => (
                  <option key={value} value={value}>
                    {label(t.labels.priority, value)}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>{t.tasks.dueAt}</span>
              <input
                type="date"
                value={dueAt}
                onChange={(e) => setDueAt(e.target.value)}
              />
            </label>
            <div className="form-actions field-wide">
              <InlineError message={formError} />
              <div className="button-row">
                <button type="submit" className="btn btn-primary" disabled={busy}>
                  {t.common.create}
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

      <InlineError message={rowError} />

      {tasks.loading && !tasks.data ? (
        <Loading t={t} />
      ) : tasks.error ? (
        <ErrorState t={t} message={tasks.error} onRetry={tasks.reload} />
      ) : list.length === 0 ? (
        <EmptyState title={t.tasks.emptyTitle} body={t.tasks.emptyBody} />
      ) : (
        <section className="card card-flush">
          <ul className="task-list">
            {list.map((task) => {
              const overdue =
                task.due_at !== null &&
                new Date(task.due_at).getTime() < now &&
                task.status !== "done" &&
                task.status !== "cancelled";
              const linkedSubject = task.request_id
                ? subjectById.get(task.request_id)
                : undefined;
              return (
                <li key={task.id} className="task-row">
                  <div className="task-main">
                    <strong className={task.status === "done" ? "task-done" : undefined}>
                      {task.title}
                    </strong>
                    {task.description && (
                      <p className="muted small task-description">{task.description}</p>
                    )}
                    <div className="chip-row">
                      <StatusChip status={task.status} t={t} />
                      <PriorityChip priority={task.priority} t={t} />
                      <Chip tone="slate">
                        {task.source === "agent" ? t.tasks.sourceAgent : t.tasks.sourceManual}
                      </Chip>
                      {task.due_at && (
                        <Chip tone={overdue ? "brick" : "neutral"}>
                          {t.tasks.dueAt}: {formatDate(task.due_at, lang)}
                          {overdue ? ` · ${t.tasks.overdue}` : ""}
                        </Chip>
                      )}
                    </div>
                    {task.request_id && (
                      <button
                        type="button"
                        className="link-button"
                        onClick={() => onOpenRequest(task.request_id as string)}
                      >
                        {t.tasks.linkedRequest}: {linkedSubject ?? task.request_id}
                      </button>
                    )}
                  </div>
                  <label className="filter-field">
                    <span>{t.tasks.status}</span>
                    <select
                      value={task.status}
                      onChange={(e) => void changeStatus(task, e.target.value)}
                    >
                      {TASK_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {label(t.labels.status, status)}
                        </option>
                      ))}
                    </select>
                  </label>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </div>
  );
}
