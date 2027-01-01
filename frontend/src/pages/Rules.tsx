import { useState, type FormEvent } from "react";

import { Chip } from "../components/Chips";
import { EmptyState, ErrorState, InlineError, Loading } from "../components/States";
import { formatDate } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { label } from "../lib/i18n";
import type { PageProps } from "../lib/props";
import type { AutomationRule, RuleActionType, RuleInput } from "../lib/types";

const CATEGORIES = [
  "billing",
  "technical_support",
  "complaint",
  "scheduling",
  "sales",
  "general",
];
const ACTIONS: RuleActionType[] = [
  "require_approval",
  "set_priority",
  "create_task",
  "draft_reply",
];

const EMPTY_FORM: RuleInput = {
  name: "",
  trigger_category: "",
  trigger_keyword: "",
  action_type: "require_approval",
  action_value: "",
  enabled: true,
};

export function RulesPage({ api, t, lang }: PageProps) {
  const rules = useLoad(() => api.listRules(), [api]);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<RuleInput>(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      const created = await api.createRule(form);
      rules.setData((current) => [created, ...(current ?? [])]);
      setForm(EMPTY_FORM);
      setFormOpen(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function toggle(rule: AutomationRule) {
    setRowError(null);
    try {
      // PATCH takes the full rule body.
      const updated = await api.updateRule(rule.id, {
        name: rule.name,
        trigger_category: rule.trigger_category,
        trigger_keyword: rule.trigger_keyword,
        action_type: rule.action_type,
        action_value: rule.action_value,
        enabled: !rule.enabled,
      });
      rules.setData((current) =>
        (current ?? []).map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch (err) {
      setRowError(err instanceof Error ? err.message : String(err));
    }
  }

  async function remove(rule: AutomationRule) {
    if (!window.confirm(t.rules.confirmDelete)) return;
    setRowError(null);
    try {
      await api.deleteRule(rule.id);
      rules.setData((current) => (current ?? []).filter((item) => item.id !== rule.id));
    } catch (err) {
      setRowError(err instanceof Error ? err.message : String(err));
    }
  }

  const list = rules.data ?? [];

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{t.rules.title}</h1>
          <p className="muted">{t.rules.subtitle}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setFormOpen((open) => !open)}
        >
          {t.rules.newRule}
        </button>
      </header>

      {formOpen && (
        <section className="card">
          <h2>{t.rules.newRule}</h2>
          <form className="form form-grid" onSubmit={submit}>
            <label className="field field-wide">
              <span>{t.rules.name}</span>
              <input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
                minLength={2}
                maxLength={160}
              />
            </label>
            <label className="field">
              <span>{t.rules.triggerCategory}</span>
              <select
                value={form.trigger_category}
                onChange={(e) => setForm({ ...form, trigger_category: e.target.value })}
              >
                <option value="">{t.rules.anyCategory}</option>
                {CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {label(t.labels.category, category)}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>{t.rules.triggerKeyword}</span>
              <input
                value={form.trigger_keyword}
                onChange={(e) => setForm({ ...form, trigger_keyword: e.target.value })}
                placeholder={t.rules.keywordPlaceholder}
                maxLength={160}
              />
            </label>
            <label className="field">
              <span>{t.rules.actionType}</span>
              <select
                value={form.action_type}
                onChange={(e) =>
                  setForm({ ...form, action_type: e.target.value as RuleActionType })
                }
              >
                {ACTIONS.map((action) => (
                  <option key={action} value={action}>
                    {label(t.labels.ruleAction, action)}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>{t.rules.actionValue}</span>
              <input
                value={form.action_value}
                onChange={(e) => setForm({ ...form, action_value: e.target.value })}
                maxLength={240}
              />
              <small className="muted">{t.rules.actionValueHint}</small>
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

      {rules.loading && !rules.data ? (
        <Loading t={t} />
      ) : rules.error ? (
        <ErrorState t={t} message={rules.error} onRetry={rules.reload} />
      ) : list.length === 0 ? (
        <EmptyState title={t.rules.emptyTitle} body={t.rules.emptyBody} />
      ) : (
        <section className="card card-flush">
          <ul className="rule-list">
            {list.map((rule) => (
              <li key={rule.id} className="rule-row">
                <div className="rule-main">
                  <strong>{rule.name}</strong>
                  <p className="muted small">
                    {t.rules.when}{" "}
                    {rule.trigger_category
                      ? label(t.labels.category, rule.trigger_category)
                      : t.rules.anyCategory}
                    {rule.trigger_keyword ? ` · «${rule.trigger_keyword}»` : ""} —{" "}
                    {t.rules.then}: {label(t.labels.ruleAction, rule.action_type)}
                    {rule.action_value ? ` (${rule.action_value})` : ""}
                  </p>
                  <div className="chip-row">
                    <Chip tone={rule.enabled ? "teal" : "slate"}>
                      {rule.enabled ? t.rules.enabled : t.rules.disabled}
                    </Chip>
                    <Chip>
                      {t.common.createdAt}: {formatDate(rule.created_at, lang)}
                    </Chip>
                  </div>
                </div>
                <div className="button-row">
                  <button
                    type="button"
                    className="btn btn-secondary btn-small"
                    onClick={() => void toggle(rule)}
                  >
                    {rule.enabled ? t.rules.disabled : t.rules.enabled}
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger-outline btn-small"
                    onClick={() => void remove(rule)}
                  >
                    {t.common.delete}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
