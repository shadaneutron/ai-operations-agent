import { label, type Strings } from "../lib/i18n";

type Tone = "neutral" | "navy" | "teal" | "brick" | "gold" | "slate";

export function Chip({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={`chip chip-${tone}`}>{children}</span>;
}

const STATUS_TONES: Record<string, Tone> = {
  new: "navy",
  queued: "gold",
  processing: "gold",
  running: "gold",
  waiting_approval: "brick",
  pending: "brick",
  processed: "teal",
  completed: "teal",
  approved: "teal",
  done: "teal",
  failed: "brick",
  rejected: "slate",
  open: "navy",
  in_progress: "gold",
  cancelled: "slate",
};

export function StatusChip({ status, t }: { status: string; t: Strings }) {
  return <Chip tone={STATUS_TONES[status] ?? "neutral"}>{label(t.labels.status, status)}</Chip>;
}

const PRIORITY_TONES: Record<string, Tone> = {
  low: "slate",
  normal: "neutral",
  high: "gold",
  urgent: "brick",
};

export function PriorityChip({ priority, t }: { priority: string; t: Strings }) {
  return (
    <Chip tone={PRIORITY_TONES[priority] ?? "neutral"}>
      {t.detail.priority}: {label(t.labels.priority, priority)}
    </Chip>
  );
}

export function CategoryChip({ category, t }: { category: string; t: Strings }) {
  return <Chip tone="navy">{label(t.labels.category, category)}</Chip>;
}

export function LanguageChip({ language, t }: { language: string; t: Strings }) {
  return <Chip tone="slate">{label(t.labels.language, language)}</Chip>;
}
