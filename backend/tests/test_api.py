from tests.conftest import auth_headers, register


def test_register_login_and_workspace_isolation(client):
    first = register(client, "first@example.com", "First Workspace")
    second = register(client, "second@example.com", "Second Workspace")

    login = client.post("/api/auth/login", json={"email": "first@example.com", "password": "password123"})
    assert login.status_code == 200

    created = client.post(
        "/api/requests",
        headers=auth_headers(first),
        json={"subject": "طلب استرداد", "body": "أريد استرداد قيمة الفاتورة", "sender_email": "a@example.com"},
    )
    assert created.status_code == 201
    request_id = created.json()["id"]
    assert created.json()["category"] == "billing"
    assert created.json()["confidence"] > 0

    # Another workspace cannot read it, even with a valid token.
    denied = client.get(f"/api/requests/{request_id}", headers=auth_headers(second))
    assert denied.status_code == 404

    # A token without membership in the requested workspace is rejected.
    forged = {
        "Authorization": f"Bearer {second['access_token']}",
        "X-Workspace-Id": first["workspaces"][0]["id"],
    }
    assert client.get("/api/requests", headers=forged).status_code == 403


def test_agent_run_approval_flow_and_audit(client):
    auth = register(client)
    headers = auth_headers(auth)
    document = client.post(
        "/api/documents",
        headers=headers,
        json={
            "title": "سياسة الاسترداد",
            "source": "policy/refunds",
            "content": "يمكن طلب استرداد الاشتراك خلال 14 يومًا. كل استرداد يحتاج موافقة مسؤول العمليات قبل التنفيذ.",
        },
    )
    assert document.status_code == 201

    request = client.post(
        "/api/requests",
        headers=headers,
        json={
            "channel": "email",
            "sender_name": "منى",
            "sender_email": "mona@example.com",
            "subject": "طلب استرداد عاجل",
            "body": "أريد استرداد قيمة الفاتورة اليوم. رقم الطلب INV-77",
        },
    ).json()
    run = client.post(f"/api/requests/{request['id']}/runs", headers=headers).json()
    processed = client.post(f"/api/runs/{run['id']}/process", headers=headers)
    assert processed.status_code == 200, processed.text
    payload = processed.json()
    assert payload["status"] == "waiting_approval"
    assert payload["provider"] == "deterministic-local"

    step_kinds = [step["kind"] for step in payload["steps"]]
    assert step_kinds[:3] == ["classify", "tool", "plan"]
    citations = payload["steps"][1]["output_data"]["citations"]
    assert citations and citations[0]["document_title"] == "سياسة الاسترداد"
    assert citations[0]["chunk_id"] and "vector_score" in citations[0]

    approvals = client.get("/api/approvals", headers=headers).json()
    assert len(approvals) == 1
    assert approvals[0]["tool_name"] == "draft_reply"

    tasks = client.get("/api/tasks", headers=headers).json()
    assert tasks and tasks[0]["source"] == "agent"

    approved = client.post(f"/api/approvals/{approvals[0]['id']}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["result"]["draft_status"] == "approved_ready_to_send"

    final_run = client.get(f"/api/runs/{run['id']}", headers=headers).json()
    assert final_run["status"] == "completed"

    audit = client.get("/api/audit-events", headers=headers).json()
    event_types = {event["event_type"] for event in audit}
    assert {"request.created", "run.queued", "approval.requested", "approval.approved"} <= event_types


def test_automation_rule_can_force_task_approval(client):
    auth = register(client)
    headers = auth_headers(auth)
    rule = client.post(
        "/api/rules",
        headers=headers,
        json={
            "name": "Refunds need approval",
            "trigger_category": "billing",
            "trigger_keyword": "refund",
            "action_type": "require_approval",
        },
    )
    assert rule.status_code == 201

    request = client.post(
        "/api/requests",
        headers=headers,
        json={"subject": "Refund request", "body": "Please refund invoice INV-1", "sender_email": "x@example.com"},
    ).json()
    run = client.post(f"/api/requests/{request['id']}/runs", headers=headers).json()
    processed = client.post(f"/api/runs/{run['id']}/process", headers=headers).json()
    approval_tools = {approval["tool_name"] for approval in processed["approvals"]}
    assert {"create_task", "draft_reply"} <= approval_tools
    assert client.get("/api/tasks", headers=headers).json() == []
