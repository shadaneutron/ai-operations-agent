import { useMemo, useState } from "react";

import { Chip } from "../components/Chips";
import { EmptyState, ErrorState, Loading } from "../components/States";
import { displayValue, formatDateTime } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { label } from "../lib/i18n";
import type { PageProps } from "../lib/props";

export function AuditPage({ api, t, lang }: PageProps) {
  const events = useLoad(() => api.listAuditEvents(), [api]);
  const [search, setSearch] = useState("");

  const visible = useMemo(() => {
    const all = events.data ?? [];
    const term = search.trim().toLowerCase();
    if (!term) return all;
    return all.filter((event) =>
      `${event.event_type} ${event.entity_type} ${event.actor_type} ${event.entity_id}`
        .toLowerCase()
        .includes(term),
    );
  }, [events.data, search]);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.audit.title}</h1>
          <p className="muted">{t.audit.subtitle}</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={events.reload}>
          {t.common.refresh}
        </button>
      </header>

      <section className="card">
        <div className="filter-row">
          <input
            className="search-input"
            type="search"
            placeholder={t.audit.searchPlaceholder}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label={t.common.search}
          />
        </div>

        {events.loading && !events.data ? (
          <Loading t={t} />
        ) : events.error ? (
          <ErrorState t={t} message={events.error} onRetry={events.reload} />
        ) : visible.length === 0 ? (
          <EmptyState title={t.audit.emptyTitle} body={t.audit.emptyBody} />
        ) : (
          <ul className="audit-list">
            {visible.map((event) => {
              const details = Object.entries(event.details ?? {}).filter(
                ([, value]) =>
                  value !== null &&
                  value !== undefined &&
                  value !== "" &&
                  typeof value !== "object",
              );
              return (
                <li key={event.id} className="audit-row">
                  <div className="audit-main">
                    <div className="chip-row">
                      <Chip tone={event.actor_type === "agent" ? "navy" : "slate"}>
                        {label(t.labels.actor, event.actor_type)}
                      </Chip>
                      <strong dir="ltr" className="mono">
                        {event.event_type}
                      </strong>
                    </div>
                    <p className="muted small">
                      {t.audit.entity}: <span dir="ltr">{event.entity_type}</span>
                      {" · "}
                      <span dir="ltr" className="mono">
                        {event.entity_id.slice(0, 8)}
                      </span>
                      {details.length > 0 &&
                        ` · ${details
                          .map(([key, value]) => `${key}: ${displayValue(value)}`)
                          .join(" · ")}`}
                    </p>
                  </div>
                  <time className="muted small audit-time">
                    {formatDateTime(event.created_at, lang)}
                  </time>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
