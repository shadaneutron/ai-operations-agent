# Agent workflow

1. **Intake:** a request arrives from the UI/API with channel, sender, subject, and body.
2. **Language and NLP:** Arabic text is normalized; language, category, sentiment, priority, urgency score, confidence, and entities such as email/reference/deadline are extracted.
3. **Retrieval:** the request is embedded and matched against workspace document chunks using vector similarity plus BM25-style lexical scoring. Hits keep document/chunk IDs and score components.
4. **Planning:** the deterministic planner creates internal actions and an approval-gated reply. If an OpenAI-compatible LLM is configured, it may propose a structured plan, but unknown tools, duplicate tools, and invalid payloads are rejected. Local invariants still require a task and approval for external replies.
5. **Automation rules:** workspace rules can raise priority or force approval based on category/keyword.
6. **Execution:** safe internal tools run automatically: create task, add customer note, schedule follow-up. `draft_reply` always waits for a person.
7. **Approval:** a reviewer approves or rejects the exact payload. Approval marks the draft ready to send; this demo does not pretend to deliver email without a mail integration.
8. **Audit:** classification, citations, plan, tool calls, approval decisions, and failures are stored as run steps and audit events. The UI shows concise decision summaries, not chain-of-thought.
9. **Retries:** queued runs are processed by the API demo action or `python -m app.worker`. Failures return to the queue until three attempts, then remain visible as failed.

## What is ML, LLM, and rules?

- **Classical ML:** external TF-IDF + logistic-regression ticket classifier training/evaluation in `ml/`.
- **NLP/retrieval:** Arabic normalization, tokenization, entity extraction, hashing embeddings, BM25-style lexical retrieval, cosine similarity, reranking.
- **LLM:** optional structured planning and grounded reply drafting through an OpenAI-compatible API.
- **Deterministic rules:** default classifier/planner, automation rules, approval policy, safety invariants, and fallback behavior.
