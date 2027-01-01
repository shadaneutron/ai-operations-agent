import { useState, type FormEvent } from "react";

import { Chip, LanguageChip } from "../components/Chips";
import { CitationCard } from "../components/CitationCard";
import { EmptyState, ErrorState, InlineError, Loading } from "../components/States";
import { formatDate, isHttpUrl, shortUrl } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { PageProps } from "../lib/props";
import type { KnowledgeDocument, SearchHit } from "../lib/types";

function DocumentCard({
  document,
  t,
  lang,
}: PageProps & { document: KnowledgeDocument }) {
  const [expanded, setExpanded] = useState(false);
  const sourceUrl = isHttpUrl(document.source_url)
    ? document.source_url
    : isHttpUrl(document.source)
      ? document.source
      : null;
  const fetched = document.fetched_at ?? null;

  return (
    <article className="card document-card">
      <header className="card-head">
        <h3>{document.title}</h3>
        {document.language && <LanguageChip language={document.language} t={t} />}
      </header>

      <div className="chip-row">
        <Chip tone="teal">
          {document.chunk_count} {t.knowledge.chunks}
        </Chip>
        <Chip>
          {fetched ? t.knowledge.fetchedAt : t.knowledge.addedAt}:{" "}
          {formatDate(fetched ?? document.created_at, lang)}
        </Chip>
        {document.content_hash && (
          <Chip tone="slate">
            {t.knowledge.hash}:{" "}
            <span dir="ltr" className="mono">
              {document.content_hash.slice(0, 12)}
            </span>
          </Chip>
        )}
      </div>

      {sourceUrl ? (
        <p className="small">
          <a href={sourceUrl} target="_blank" rel="noreferrer" className="source-link">
            {t.common.openSource}: <span dir="ltr">{shortUrl(sourceUrl)}</span>
          </a>
        </p>
      ) : (
        document.source && (
          <p className="muted small">
            {t.common.source}: {document.source}
          </p>
        )
      )}

      <p className={`document-excerpt${expanded ? " document-excerpt-open" : ""}`}>
        {expanded ? document.content : document.content.slice(0, 280)}
        {!expanded && document.content.length > 280 ? "…" : ""}
      </p>
      {document.content.length > 280 && (
        <button
          type="button"
          className="btn btn-ghost btn-small"
          onClick={() => setExpanded((value) => !value)}
        >
          {expanded ? t.knowledge.hideContent : t.knowledge.showContent}
        </button>
      )}
    </article>
  );
}

export function KnowledgePage({ api, t, lang }: PageProps) {
  const documents = useLoad(() => api.listDocuments(), [api]);

  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  async function search(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setSearching(true);
    setSearchError(null);
    try {
      setHits(await api.searchDocuments(query.trim()));
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : String(err));
      setHits(null);
    } finally {
      setSearching(false);
    }
  }

  async function addDocument(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const created = await api.createDocument({
        title,
        source: source.trim() || "manual",
        content,
      });
      documents.setData((current) => [created, ...(current ?? [])]);
      setTitle("");
      setSource("");
      setContent("");
      setFormOpen(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const list = documents.data ?? [];

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.knowledge.title}</h1>
          <p className="muted">{t.knowledge.subtitle}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setFormOpen((open) => !open)}
        >
          {t.knowledge.addDocument}
        </button>
      </header>

      <section className="card">
        <form className="search-form" onSubmit={search}>
          <input
            className="search-input"
            type="search"
            placeholder={t.knowledge.searchPlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={t.knowledge.searchButton}
          />
          <button type="submit" className="btn btn-primary" disabled={searching}>
            {t.knowledge.searchButton}
          </button>
        </form>
        <InlineError message={searchError} />
        {searching && <Loading t={t} />}
        {hits !== null && !searching && (
          <>
            <h2 className="section-title">
              {t.knowledge.searchResults} ({hits.length})
            </h2>
            {hits.length === 0 ? (
              <p className="muted">{t.knowledge.noHits}</p>
            ) : (
              <div className="citation-list">
                {hits.map((hit) => (
                  <CitationCard
                    key={hit.chunk_id}
                    t={t}
                    citation={{
                      document_title: hit.document_title,
                      chunk_id: hit.chunk_id,
                      content: hit.content,
                      score: hit.score,
                      heading: hit.heading,
                      source_url: hit.source_url,
                      document_source: hit.document_source,
                    }}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </section>

      {formOpen && (
        <section className="card">
          <h2>{t.knowledge.addDocument}</h2>
          <form className="form form-grid" onSubmit={addDocument}>
            <label className="field">
              <span>{t.knowledge.docTitle}</span>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
                minLength={2}
                maxLength={240}
              />
            </label>
            <label className="field">
              <span>{t.knowledge.docSource}</span>
              <input
                value={source}
                onChange={(e) => setSource(e.target.value)}
                maxLength={240}
              />
            </label>
            <label className="field field-wide">
              <span>{t.knowledge.docContent}</span>
              <textarea
                value={content}
                onChange={(e) => setContent(e.target.value)}
                required
                minLength={20}
                rows={8}
              />
              <small className="muted">{t.knowledge.docContentHint}</small>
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

      <h2 className="section-title">
        {t.knowledge.documents}
        {documents.data ? ` (${list.length})` : ""}
      </h2>
      {documents.loading && !documents.data ? (
        <Loading t={t} />
      ) : documents.error ? (
        <ErrorState t={t} message={documents.error} onRetry={documents.reload} />
      ) : list.length === 0 ? (
        <EmptyState title={t.knowledge.emptyTitle} body={t.knowledge.emptyBody} />
      ) : (
        <div className="document-grid">
          {list.map((document) => (
            <DocumentCard key={document.id} document={document} api={api} t={t} lang={lang} />
          ))}
        </div>
      )}
    </div>
  );
}
