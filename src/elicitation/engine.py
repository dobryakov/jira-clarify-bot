from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from src.config import settings
from src.context.pack_builder import ContextPack, build_context_pack
from src.elicitation.llm import LLMClient
from src.ports.jira import Issue, JiraPort

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a requirements clarification assistant for Jira issues.
Use the provided project context to ask grounded business-language questions (3-5 per round).
Never expose internal chunk IDs to the customer; put citations only in internal_citations.
Respond in JSON only."""


@dataclass
class ElicitationState:
    round: int = 0
    phase: str = "questions"  # questions | draft | done
    processed_comment_ids: set[str] = field(default_factory=set)
    internal_log: list[dict[str, Any]] = field(default_factory=list)


class ElicitationEngine:
    def __init__(self, jira: JiraPort, llm: LLMClient | None = None) -> None:
        self.jira = jira
        self.llm = llm or LLMClient()
        self._states: dict[str, ElicitationState] = {}

    def reset(self) -> None:
        self._states.clear()

    def state(self, key: str) -> ElicitationState:
        if key not in self._states:
            self._states[key] = ElicitationState()
        return self._states[key]

    def on_issue_created(self, payload: dict[str, Any], *, use_context: bool = True) -> dict[str, Any]:
        if hasattr(self.jira, "seed_issue"):
            issue = self.jira.seed_issue(payload)  # type: ignore[attr-defined]
        else:
            key = payload.get("issue", payload).get("key") or payload.get("key")
            issue = self.jira.get_issue(key)  # type: ignore[arg-type]
            if not issue:
                raise KeyError(f"Issue {key} not found")
        return self._ask_questions(issue, use_context=use_context)

    def on_comment_added(self, payload: dict[str, Any], *, use_context: bool = True) -> dict[str, Any]:
        comment = payload.get("comment", payload)
        issue_key = (
            payload.get("issue", {}).get("key")
            or comment.get("issueKey")
            or payload.get("issueKey")
        )
        if not issue_key:
            raise ValueError("issue key missing in comment payload")

        comment_id = str(comment.get("id", comment.get("commentId", "")))
        author = _comment_author(comment)
        body = _comment_body(comment).strip()

        if author == settings.bot_author or author.endswith("-bot"):
            return {"skipped": True, "reason": "bot comment"}

        st = self.state(issue_key)
        if comment_id and comment_id in st.processed_comment_ids:
            return {"skipped": True, "reason": "duplicate comment", "commentId": comment_id}

        issue = self.jira.get_issue(issue_key)
        if not issue:
            raise KeyError(f"Issue {issue_key} not found")

        if _is_approve(body):
            return self._handle_approve(issue, use_context=use_context)

        if comment_id:
            st.processed_comment_ids.add(comment_id)

        if st.phase == "questions":
            if st.round >= settings.max_clarify_rounds:
                self.jira.add_comment(
                    issue_key,
                    "Достигнут лимит раундов уточнений. Эскалация PO: постановка не завершена.",
                    author=settings.bot_author,
                )
                return {"action": "escalated", "round": st.round}
            return self._produce_draft(issue, customer_reply=body, use_context=use_context)

        return {"skipped": True, "reason": "no action for phase", "phase": st.phase}

    def _ask_questions(self, issue: Issue, *, use_context: bool) -> dict[str, Any]:
        pack = build_context_pack(issue, use_context=use_context)
        result = self.llm.complete_json(
            SYSTEM_PROMPT,
            _user_questions(pack, use_context),
        )
        questions = result.get("questions", [])[: settings.profile.max_questions_per_round]
        if len(questions) < 3 and settings.use_mock_llm:
            questions = (questions + _fallback_questions())[: settings.profile.max_questions_per_round]

        body = _format_questions_comment(questions)
        self.jira.add_comment(issue.key, body, author=settings.bot_author)
        st = self.state(issue.key)
        st.round += 1
        st.phase = "questions"
        st.internal_log.append(
            {
                "action": "questions",
                "round": st.round,
                "citations": result.get("internal_citations", []),
                "context": use_context,
            }
        )
        logger.info("questions posted", extra={"issue": issue.key, "count": len(questions)})
        return {"action": "questions", "count": len(questions), "issueKey": issue.key}

    def _produce_draft(self, issue: Issue, *, customer_reply: str, use_context: bool) -> dict[str, Any]:
        pack = build_context_pack(issue, use_context=use_context)
        result = self.llm.complete_json(
            SYSTEM_PROMPT,
            _user_draft(pack, customer_reply),
        )
        ac = result.get("acceptance_criteria", [])
        if not ac or not _valid_ac(ac):
            self.jira.add_comment(
                issue.key,
                "Не могу предложить финальную постановку: критерии приёмки пустые или не проверяемы. "
                "Дополните ответ измеримыми критериями.",
                author=settings.bot_author,
            )
            return {"action": "blocked", "reason": "invalid AC"}

        description = result.get("description", "")
        diff = result.get("diff_summary", "")
        body = _format_draft_comment(description, ac, diff, issue.description)
        self.jira.add_comment(issue.key, body, author=settings.bot_author)

        st = self.state(issue.key)
        st.phase = "draft"
        st.internal_log.append(
            {
                "action": "draft",
                "citations": result.get("internal_citations", []),
                "draft": description,
                "acceptance_criteria": ac,
            }
        )
        return {"action": "draft", "issueKey": issue.key}

    def _handle_approve(self, issue: Issue, *, use_context: bool) -> dict[str, Any]:
        st = self.state(issue.key)
        draft_entry = next((e for e in reversed(st.internal_log) if e.get("action") == "draft"), None)
        if not draft_entry:
            last = _latest_bot_draft(issue)
            if not last:
                self.jira.add_comment(
                    issue.key,
                    "Нельзя подтвердить: нет черновика постановки от бота. Дождитесь черновика с AC.",
                    author=settings.bot_author,
                )
                return {"action": "blocked", "reason": "no draft"}
            description, ac = last
        else:
            description = draft_entry["draft"]
            ac = list(draft_entry.get("acceptance_criteria") or [])
            if not ac:
                ac = _extract_ac_from_draft(description)

        if not ac or not _valid_ac(ac):
            self.jira.add_comment(
                issue.key,
                "Approve отклонён: в черновике нет проверяемых критериев приёмки.",
                author=settings.bot_author,
            )
            return {"action": "blocked", "reason": "empty AC on approve"}

        self.jira.update_description(issue.key, description)
        self.jira.transition(issue.key, "Ready for dev")
        self.jira.add_comment(
            issue.key,
            "Постановка подтверждена. Description обновлён, статус: **Ready for dev**.",
            author=settings.bot_author,
        )
        st.phase = "done"
        st.internal_log.append({"action": "approved", "citations": draft_entry.get("citations", []) if draft_entry else []})
        return {"action": "approved", "issueKey": issue.key, "status": "Ready for dev"}


def _user_questions(pack: ContextPack, use_context: bool) -> str:
    mode = "with project context" if use_context else "generic (no project context)"
    return (
        f"TASK:QUESTIONS\n"
        f"Task: generate clarify questions ({mode}).\n"
        f"Return JSON: {{\"questions\": [\"...\"], \"internal_citations\": [\"...\"]}}\n\n"
        f"{pack.to_prompt_block()}"
    )


def _user_draft(pack: ContextPack, customer_reply: str) -> str:
    return (
        "TASK:DRAFT\n"
        "Task: gap analysis after answers; draft description + AC.\n"
        f'Customer reply:\n{customer_reply}\n\n'
        'Return JSON: {"description": "markdown", "acceptance_criteria": ["..."], '
        '"diff_summary": "...", "internal_citations": ["..."]}\n\n'
        f"{pack.to_prompt_block()}"
    )


def _format_questions_comment(questions: list[str]) -> str:
    lines = ["**Clarify** — уточните, пожалуйста:", ""]
    for i, q in enumerate(questions, 1):
        lines.append(f"{i}. {q}")
    lines.extend(["", "_Ответьте в комментарии. Когда постановка устроит — напишите `approve`._"])
    return "\n".join(lines)


def _format_draft_comment(description: str, ac: list[str], diff: str, previous: str) -> str:
    ac_lines = "\n".join(f"- {c}" for c in ac)
    prev = previous.strip() or "(пусто)"
    return (
        "**Черновик постановки** (проверьте и напишите `approve`):\n\n"
        f"{description}\n\n"
        f"**Критерии приёмки:**\n{ac_lines}\n\n"
        f"**Что изменилось:** {diff}\n\n"
        f"**Было в description:**\n{prev[:500]}"
    )


def _is_approve(body: str) -> bool:
    return body.strip().lower() in {"approve", "approved", "подтверждаю", "ок", "ok"}


def _comment_author(comment: dict[str, Any]) -> str:
    author = comment.get("author", {})
    if isinstance(author, dict):
        return author.get("displayName") or author.get("name", "unknown")
    return str(author or "unknown")


def _comment_body(comment: dict[str, Any]) -> str:
    body = comment.get("body", "")
    if isinstance(body, dict):
        from src.adapters.in_memory_jira import _adf_to_text

        return _adf_to_text(body)
    return str(body)


def _valid_ac(ac: list[Any]) -> bool:
    return all(isinstance(c, str) and len(c.strip()) > 10 for c in ac)


def _extract_ac_from_draft(description: str) -> list[str]:
    lines = description.splitlines()
    ac: list[str] = []
    in_ac = False
    for line in lines:
        if "acceptance" in line.lower() or "критерии" in line.lower():
            in_ac = True
            continue
        if in_ac and line.strip().startswith(("1.", "2.", "-", "*")):
            ac.append(line.lstrip("0123456789.*- ").strip())
    return ac


def _latest_bot_draft(issue: Issue) -> tuple[str, list[str]] | None:
    for c in reversed(issue.comments):
        if c.get("author") == settings.bot_author and "Черновик постановки" in c.get("body", ""):
            body = c["body"]
            start = body.find("**Черновик постановки**")
            if start >= 0:
                chunk = body[start:]
                return chunk, _extract_ac_from_draft(chunk)
    return None


def _fallback_questions() -> list[str]:
    return [
        "Какие системы затронуты?",
        "Кто основные акторы?",
        "Что считается готовым результатом?",
    ]
