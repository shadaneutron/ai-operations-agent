import { formatScore, isHttpUrl, shortUrl } from "../lib/format";
import type { Strings } from "../lib/i18n";
import type { Citation } from "../lib/types";

/**
 * One retrieved knowledge-base passage: excerpt, relevance score,
 * and a link to the real source page when the API provides one.
 */
export function CitationCard({ citation, t }: { citation: Citation; t: Strings }) {
  const title = citation.document_title ?? citation.title ?? t.common.unknown;
  const excerpt = citation.content ?? citation.excerpt ?? "";
  const sourceUrl = isHttpUrl(citation.source_url)
    ? citation.source_url
    : isHttpUrl(citation.source)
      ? citation.source
      : isHttpUrl(citation.document_source)
        ? citation.document_source
        : null;
  const sourceName = citation.document_source ?? citation.source ?? null;

  return (
    <article className="citation-card">
      <header className="citation-head">
        <h4>{title}</h4>
        {typeof citation.score === "number" && (
          <span className="citation-score" title={t.common.score}>
            {formatScore(citation.score)}
          </span>
        )}
      </header>
      {citation.heading && <p className="citation-heading">{citation.heading}</p>}
      {excerpt && <p className="citation-excerpt">{excerpt}</p>}
      <footer className="citation-foot">
        {sourceUrl ? (
          <a href={sourceUrl} target="_blank" rel="noreferrer" className="source-link">
            {t.common.openSource}: <span dir="ltr">{shortUrl(sourceUrl)}</span>
          </a>
        ) : sourceName ? (
          <span className="muted">
            {t.common.source}: {sourceName}
          </span>
        ) : null}
      </footer>
    </article>
  );
}
