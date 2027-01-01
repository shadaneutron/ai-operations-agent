import type { Strings } from "../lib/i18n";

export type Section = "inbox" | "approvals" | "tasks" | "knowledge" | "rules" | "audit";

const SECTIONS: Section[] = ["inbox", "approvals", "tasks", "knowledge", "rules", "audit"];

export function Sidebar({
  t,
  section,
  pendingApprovals,
  onNavigate,
}: {
  t: Strings;
  section: Section;
  pendingApprovals: number | null;
  onNavigate: (section: Section) => void;
}) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          و
        </span>
        <span className="brand-text">
          <strong>{t.appName}</strong>
          <small>{t.disclaimerShort}</small>
        </span>
      </div>
      <nav className="side-nav" aria-label={t.appName}>
        {SECTIONS.map((item) => (
          <button
            key={item}
            type="button"
            className={`nav-item${section === item ? " nav-item-active" : ""}`}
            aria-current={section === item ? "page" : undefined}
            onClick={() => onNavigate(item)}
          >
            <span>{t.nav[item]}</span>
            {item === "approvals" && pendingApprovals !== null && pendingApprovals > 0 && (
              <span className="nav-badge">{pendingApprovals}</span>
            )}
          </button>
        ))}
      </nav>
      <p className="sidebar-note">{t.disclaimerLong}</p>
    </aside>
  );
}
