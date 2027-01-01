import type { Strings } from "../lib/i18n";

export function Loading({ t }: { t: Strings }) {
  return (
    <div className="state-box" role="status">
      <span className="spinner" aria-hidden="true" />
      <p>{t.common.loading}</p>
    </div>
  );
}

export function ErrorState({
  t,
  message,
  onRetry,
}: {
  t: Strings;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state-box state-error" role="alert">
      <p className="state-title">{t.common.errorTitle}</p>
      <p className="muted">{message}</p>
      {onRetry && (
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          {t.common.retry}
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, body }: { title: string; body?: string }) {
  return (
    <div className="state-box">
      <p className="state-title">{title}</p>
      {body && <p className="muted">{body}</p>}
    </div>
  );
}

/** Inline form/action error line. */
export function InlineError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p className="inline-error" role="alert">
      {message}
    </p>
  );
}
