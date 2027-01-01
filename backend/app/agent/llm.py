"""Optional OpenAI-compatible LLM provider.

The LLM never executes anything directly. It may propose a structured plan
and a grounded draft; every proposed tool call is validated against the tool
registry schemas and local approval policy before the executor sees it.
Invalid output is rejected and the deterministic planner is used instead.
"""

from __future__ import annotations

import json

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.agent.tools import TOOL_REGISTRY
from app.config import get_settings


class LLMAction(BaseModel):
    tool_name: str
    title: str = Field(min_length=2, max_length=240)
    payload: dict
    reason: str = ""


class LLMPlan(BaseModel):
    summary: str = Field(default="", max_length=500)
    actions: list[LLMAction] = Field(min_length=1, max_length=6)


def parse_llm_plan(raw: str | dict) -> LLMPlan:
    """Parse and validate an LLM plan. Raises ValueError on unsafe output."""
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        plan = LLMPlan.model_validate(data)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise ValueError(f"Invalid LLM plan: {exc}") from exc

    seen: set[str] = set()
    for action in plan.actions:
        definition = TOOL_REGISTRY.get(action.tool_name)
        if definition is None:
            raise ValueError(f"LLM proposed unknown tool: {action.tool_name}")
        if action.tool_name in seen:
            raise ValueError(f"LLM proposed duplicate tool: {action.tool_name}")
        seen.add(action.tool_name)
        try:
            validated = definition.input_model.model_validate(action.payload)
        except ValidationError as exc:
            raise ValueError(f"Invalid payload for {action.tool_name}: {exc}") from exc
        action.payload = validated.model_dump()
    return plan


class DraftProvider:
    """Writes customer-facing drafts and optional structured plans."""

    @property
    def name(self) -> str:
        settings = get_settings()
        return f"openai-compatible:{settings.llm_model}" if self._configured() else "deterministic-local"

    def _configured(self) -> bool:
        settings = get_settings()
        return bool(settings.llm_base_url and settings.llm_api_key and settings.llm_model)

    def _chat(self, prompt: str, *, json_mode: bool = False) -> str:
        settings = get_settings()
        payload: dict = {
            "model": settings.llm_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        response = httpx.post(
            settings.llm_base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json=payload,
            timeout=25,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def structured_plan(
        self,
        *,
        subject: str,
        body: str,
        category: str,
        priority: str,
        citations: list[dict],
    ) -> LLMPlan | None:
        if not self._configured():
            return None
        tools = {
            name: {
                "description": definition.description,
                "policy": definition.policy,
                "input_schema": definition.input_model.model_json_schema(),
            }
            for name, definition in TOOL_REGISTRY.items()
            if name != "search_documents"
        }
        prompt = (
            "Return JSON only with keys summary and actions. Each action has tool_name, title, "
            "payload, reason. Use only these tools and payload schemas. External replies must use "
            "draft_reply. Do not invent customer facts.\n"
            f"Tools: {json.dumps(tools, ensure_ascii=False)}\n"
            f"Category: {category}; priority: {priority}\nSubject: {subject}\nMessage: {body}\n"
            f"Retrieved context: {json.dumps(citations, ensure_ascii=False)}"
        )
        try:
            return parse_llm_plan(self._chat(prompt, json_mode=True))
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
            return None

    def draft_reply(self, *, language: str, subject: str, body: str, citations: list[dict]) -> str:
        if self._configured():
            context = "\n\n".join(
                f"[{item['document_title']}#{item['chunk_id']}] {item['content']}" for item in citations[:3]
            )
            prompt = (
                "Write a concise, polite customer reply grounded only in the supplied company context. "
                "Do not promise a refund, discount, or deadline unless the context says so. "
                "Do not mention internal reasoning.\n"
                f"Language: {language}\nSubject: {subject}\nCustomer message: {body}\nContext: {context}"
            )
            try:
                generated = self._chat(prompt)
                if generated:
                    return generated
            except (httpx.HTTPError, KeyError, IndexError, TypeError):
                pass
        return self._local_draft(language, subject, citations)

    @staticmethod
    def _local_draft(language: str, subject: str, citations: list[dict]) -> str:
        """Deterministic draft grounded in the top retrieved policy excerpt.

        It quotes a short excerpt from the real source document and links to
        it, instead of inventing policy. A human still approves before send.
        """
        top = citations[0] if citations else {}
        title = top.get("document_title", "")
        source_url = top.get("source_url", "")
        excerpt = " ".join(str(top.get("content", "")).split())
        if len(excerpt) > 320:
            excerpt = excerpt[:320].rsplit(" ", 1)[0] + "…"
        if language in {"ar", "mixed"}:
            lines = [
                "مرحبًا، شكرًا لتواصلك معنا.",
                f"استلمنا طلبك بخصوص «{subject}» وسيراجعه فريق العمليات ويتابع معك.",
            ]
            if excerpt:
                lines.append(f"وفقًا لصفحة «{title}» المنشورة: «{excerpt}»")
            if source_url:
                lines.append(f"المصدر: {source_url}")
            lines.append("لو عندك رقم طلب أو مرجع للعملية، ابعته لنا عشان نكمل المتابعة بسرعة.")
            return "\n".join(lines)
        lines = [
            "Hello, thank you for contacting us.",
            f"We received your request about “{subject}” and our operations team will review it and follow up.",
        ]
        if excerpt:
            lines.append(f"According to the published “{title}” page: “{excerpt}”")
        if source_url:
            lines.append(f"Source: {source_url}")
        lines.append("If you have an order or transaction reference, please share it so we can continue faster.")
        return "\n".join(lines)
