import type {
  AgentRun,
  Approval,
  AuditEvent,
  AuthResponse,
  AutomationRule,
  KnowledgeDocument,
  Metrics,
  NewRequest,
  RuleInput,
  SearchHit,
  SupportRequest,
  Task,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** FastAPI errors: detail is a string, or a list of validation items. */
function errorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : "",
        )
        .filter(Boolean);
      if (parts.length) return parts.join(" · ");
    }
  }
  return `Request failed (${status})`;
}

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(errorMessage(payload, response.status), response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Unauthenticated calls (login / register). */
export async function authRequest(
  path: "/auth/login" | "/auth/register",
  body: Record<string, string>,
): Promise<AuthResponse> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return parse<AuthResponse>(response);
}

/** Typed client for one signed-in workspace. */
export class Api {
  constructor(
    private readonly token: string,
    private readonly workspaceId: string,
  ) {}

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${this.token}`,
        "X-Workspace-Id": this.workspaceId,
        ...(init.headers ?? {}),
      },
    });
    return parse<T>(response);
  }

  private post<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>(path, {
      method: "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  }

  me(): Promise<AuthResponse> {
    return this.request<AuthResponse>("/auth/me");
  }

  metrics(): Promise<Metrics> {
    return this.request<Metrics>("/metrics");
  }

  listRequests(): Promise<SupportRequest[]> {
    return this.request<SupportRequest[]>("/requests");
  }

  getRequest(id: string): Promise<SupportRequest> {
    return this.request<SupportRequest>(`/requests/${id}`);
  }

  createRequest(body: NewRequest): Promise<SupportRequest> {
    return this.post<SupportRequest>("/requests", body);
  }

  queueRun(requestId: string): Promise<AgentRun> {
    return this.post<AgentRun>(`/requests/${requestId}/runs`);
  }

  listRuns(): Promise<AgentRun[]> {
    return this.request<AgentRun[]>("/runs");
  }

  getRun(id: string): Promise<AgentRun> {
    return this.request<AgentRun>(`/runs/${id}`);
  }

  processRun(id: string): Promise<AgentRun> {
    return this.post<AgentRun>(`/runs/${id}/process`);
  }

  listApprovals(): Promise<Approval[]> {
    return this.request<Approval[]>("/approvals");
  }

  decideApproval(id: string, approved: boolean): Promise<Approval> {
    return this.post<Approval>(`/approvals/${id}/${approved ? "approve" : "reject"}`);
  }

  listTasks(): Promise<Task[]> {
    return this.request<Task[]>("/tasks");
  }

  createTask(body: {
    title: string;
    description?: string;
    priority?: string;
    due_at?: string | null;
  }): Promise<Task> {
    return this.post<Task>("/tasks", body);
  }

  patchTask(
    id: string,
    body: { status?: string; priority?: string; title?: string; description?: string },
  ): Promise<Task> {
    return this.request<Task>(`/tasks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  }

  listDocuments(): Promise<KnowledgeDocument[]> {
    return this.request<KnowledgeDocument[]>("/documents");
  }

  createDocument(body: {
    title: string;
    source: string;
    content: string;
  }): Promise<KnowledgeDocument> {
    return this.post<KnowledgeDocument>("/documents", body);
  }

  searchDocuments(query: string): Promise<SearchHit[]> {
    return this.request<SearchHit[]>(
      `/documents/search?q=${encodeURIComponent(query)}`,
    );
  }

  listRules(): Promise<AutomationRule[]> {
    return this.request<AutomationRule[]>("/rules");
  }

  createRule(body: RuleInput): Promise<AutomationRule> {
    return this.post<AutomationRule>("/rules", body);
  }

  /** PATCH /rules/{id} takes the full RuleIn body, not a partial. */
  updateRule(id: string, body: RuleInput): Promise<AutomationRule> {
    return this.request<AutomationRule>(`/rules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  }

  deleteRule(id: string): Promise<void> {
    return this.request<void>(`/rules/${id}`, { method: "DELETE" });
  }

  listAuditEvents(): Promise<AuditEvent[]> {
    return this.request<AuditEvent[]>("/audit-events");
  }
}
