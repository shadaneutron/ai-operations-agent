export interface Workspace {
  id: string;
  name: string;
  slug: string;
  role: string;
}

export interface AuthResponse {
  access_token: string;
  user: { id: string; email: string; full_name: string };
  workspaces: Workspace[];
}

export interface IncomingRequest {
  id: string;
  channel: string;
  sender_name: string;
  sender_email: string;
  subject: string;
  body: string;
  status: string;
  category: string;
  priority: string;
  sentiment: string;
  language: string;
  confidence: number;
  urgency_score: number;
  entities: Record<string, unknown>;
  created_at: string;
}

export interface Citation {
  document_id: string;
  document_title: string;
  chunk_id: string;
  content: string;
  score: number;
  vector_score: number;
  lexical_score: number;
  heading: string;
  embedding_provider: string;
}

export interface RunStep {
  id: string;
  sequence: number;
  kind: string;
  title: string;
  status: string;
  input_data: Record<string, any>;
  output_data: Record<string, any>;
  created_at: string;
}

export interface Approval {
  id: string;
  run_id: string;
  tool_name: string;
  title: string;
  payload: Record<string, any>;
  status: string;
  result: Record<string, any>;
  created_at: string;
}

export interface AgentRun {
  id: string;
  request_id: string;
  status: string;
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
  status: string;
  priority: string;
  due_at: string | null;
  source: string;
  created_at: string;
}

export interface CompanyDocument {
  id: string;
  title: string;
  source: string;
  content: string;
  chunk_count: number;
  created_at: string;
}

export interface AutomationRule {
  id: string;
  name: string;
  trigger_category: string;
  trigger_keyword: string;
  action_type: string;
  action_value: string;
  enabled: boolean;
  created_at: string;
}

export interface AuditEvent {
  id: string;
  actor_type: string;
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
}
