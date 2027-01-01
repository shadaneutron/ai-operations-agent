// API shapes mirroring backend/app/schemas.py.
// Fields marked optional are being added by the backend v2 work
// (Vodafone knowledge-base provenance); the UI must render fine
// whether or not the server sends them yet.

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  role: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
  workspaces: Workspace[];
}

export type Channel = "manual" | "email" | "message" | "form";

export interface SupportRequest {
  id: string;
  workspace_id: string;
  channel: string;
  sender_name: string;
  sender_email: string;
  subject: string;
  body: string;
  status: string; // new | queued | processing | waiting_approval | processed
  category: string; // billing | technical_support | complaint | scheduling | sales | general | ...
  priority: string; // low | normal | high | urgent
  sentiment: string; // positive | neutral | negative
  language: string; // ar | en
  confidence: number;
  urgency_score: number;
  entities: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface NewRequest {
  channel: Channel;
  sender_name: string;
  sender_email: string;
  subject: string;
  body: string;
}

export interface RunStep {
  id: string;
  sequence: number;
  kind: string; // classify | tool | plan | approval
  title: string;
  status: string; // completed | waiting_approval | failed
  input_data: Record<string, unknown>;
  output_data: Record<string, unknown>;
  created_at: string;
}

export interface Approval {
  id: string;
  run_id: string;
  tool_name: string;
  title: string;
  payload: Record<string, unknown>;
  status: string; // pending | approved | rejected
  result: Record<string, unknown>;
  created_at: string;
}

export interface AgentRun {
  id: string;
  workspace_id: string;
  request_id: string;
  status: string; // queued | running | waiting_approval | completed | failed
  provider: string;
  summary: string;
  error: string;
  attempts: number;
  created_at: string;
  steps: RunStep[];
  approvals: Approval[];
}

export interface Task {
  id: string;
  request_id: string | null;
  title: string;
  description: string;
  status: string; // open | in_progress | done | cancelled
  priority: string;
  due_at: string | null;
  source: string; // manual | agent
  created_at: string;
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  source: string;
  content: string;
  created_at: string;
  chunk_count: number;
  // v2 provenance (optional until backend ships them)
  source_url?: string | null;
  fetched_at?: string | null;
  content_hash?: string | null;
  language?: string | null;
}

export interface SearchHit {
  document_id: string;
  document_title: string;
  chunk_id: string;
  content: string;
  score: number;
  vector_score?: number;
  lexical_score?: number;
  heading?: string;
  char_start?: number;
  char_end?: number;
  embedding_provider?: string;
  // v2 provenance (optional until backend ships them)
  source_url?: string | null;
  document_source?: string | null;
}

/** A citation as embedded in a run step's output_data.citations. */
export interface Citation {
  document_id?: string;
  document_title?: string;
  title?: string;
  chunk_id?: string;
  content?: string;
  excerpt?: string;
  score?: number;
  heading?: string;
  source_url?: string | null;
  document_source?: string | null;
  source?: string | null;
}

export type RuleActionType =
  | "require_approval"
  | "set_priority"
  | "create_task"
  | "draft_reply";

export interface AutomationRule {
  id: string;
  name: string;
  trigger_category: string;
  trigger_keyword: string;
  action_type: RuleActionType;
  action_value: string;
  enabled: boolean;
  created_at: string;
}

export interface RuleInput {
  name: string;
  trigger_category: string;
  trigger_keyword: string;
  action_type: RuleActionType;
  action_value: string;
  enabled: boolean;
}

export interface AuditEvent {
  id: string;
  actor_type: string; // user | agent | system
  event_type: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface Metrics {
  requests_total: number;
  requests_by_category: Record<string, number>;
  runs_total: number;
  runs_waiting_approval: number;
  approvals_pending: number;
  tasks_open: number;
  documents_total: number;
  automation_rules_enabled: number;
  // v2 additions (optional until backend ships them)
  documents_chunks?: number;
  approvals_approved?: number;
  runs_completed?: number;
}
