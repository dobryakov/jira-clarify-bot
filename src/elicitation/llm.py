from __future__ import annotations

import json
from typing import Any

import httpx

from src.config import settings


class LLMClient:
    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        if settings.use_mock_llm:
            return _mock_response(user)
        return _openai_json(system, user)


def _openai_json(system: str, user: str) -> dict[str, Any]:
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"}
    payload = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
    }
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
    return json.loads(content)


def _mock_response(user: str) -> dict[str, Any]:
    if "TASK:DRAFT" in user:
        return _mock_draft()
    if "TASK:QUESTIONS" in user:
        return _mock_questions()
    return {"message": "Acknowledged", "internal_citations": []}


def _mock_questions() -> dict[str, Any]:
    return {
            "questions": [
                "В архитектуре каталог разделён: полный индекс в Elasticsearch и B2B-витрина в PostgreSQL. Отчёт нужен по всему каталогу или только по B2B-витрине?",
                "Для витрины зафиксирован SLA p99 200 ms — это жёсткое ограничение и для пакетного отчёта, или допустима отдельная договорённость по времени выгрузки?",
                "Похожий тикет PROJ-89 закрывал квартальный отчёт по продажам B2B — это расширение того же отчёта или новая выгрузка по ассортименту каталога?",
                "В глоссарии ERP — 1С и SAP; интеграция с ERP в scope этого тикета или только выгрузка из нашей витрины?",
                "В документации нет политики хранения PII для отчётов — какой срок хранения файла и кто имеет доступ?",
            ],
            "internal_citations": [
                "bible#system-map",
                "bible#nfr",
                "corpus/b2b-vitrine",
                "PROJ-89",
            ],
    }


def _mock_draft() -> dict[str, Any]:
    return {
            "description": (
                "## Goal\n"
                "B2B sales catalog export report for the current quarter with agreed SLA.\n\n"
                "## Scope\n"
                "In: read-only export from B2B storefront PostgreSQL, CSV to S3.\n"
                "Out: Elasticsearch full index rebuild, ERP write-back.\n\n"
                "## Acceptance criteria\n"
                "1. Report includes SKU, name, list price, stock flag for all active B2B offers.\n"
                "2. Generation completes within 15 minutes for up to 50k SKUs.\n"
                "3. File lands in `s3://demo-reports/b2b/` with date partition.\n"
                "4. PII fields excluded per data policy.\n"
            ),
            "acceptance_criteria": [
                "Report includes SKU, name, list price, stock flag for active B2B offers",
                "Generation completes within 15 minutes for up to 50k SKUs",
                "CSV delivered to s3://demo-reports/b2b/ with date partition",
                "No PII columns in export",
            ],
            "diff_summary": "Added goal, scoped B2B vitrine only, measurable AC from bible/corpus.",
            "internal_citations": ["bible#integrations", "corpus/catalog-api", "PROJ-89"],
    }
