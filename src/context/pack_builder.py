from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from src.config import settings
from src.ports.jira import Issue


@dataclass
class ContextPack:
    issue_key: str
    summary: str
    issue_text: str
    bible_excerpt: str
    corpus_hits: list[dict[str, str]] = field(default_factory=list)
    similar_issues: list[dict[str, str]] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        lines = [
            f"## Issue {self.issue_key}: {self.summary}",
            self.issue_text or "(no description)",
            "",
            "## Project Bible (L1)",
            self.bible_excerpt or "(none)",
        ]
        if self.corpus_hits:
            lines.extend(["", "## Corpus excerpts (L2)"])
            for hit in self.corpus_hits:
                lines.append(f"### {hit['title']} ({hit['path']})")
                lines.append(hit["excerpt"])
        if self.similar_issues:
            lines.extend(["", "## Similar closed issues (L3)"])
            for sim in self.similar_issues:
                lines.append(f"- {sim['key']}: {sim['summary']} — {sim.get('outcome', '')}")
        return "\n".join(lines)


def build_context_pack(issue: Issue, *, use_context: bool = True) -> ContextPack:
    text = f"{issue.summary}\n{issue.description}".strip()
    keywords = _extract_keywords(text)

    if not use_context:
        return ContextPack(
            issue_key=issue.key,
            summary=issue.summary,
            issue_text=issue.description,
            bible_excerpt="",
            keywords=keywords,
        )

    bible = _load_bible_sections(keywords)
    corpus = _search_corpus(keywords)
    similar = _load_similar_issues(issue, keywords)

    return ContextPack(
        issue_key=issue.key,
        summary=issue.summary,
        issue_text=issue.description,
        bible_excerpt=bible,
        corpus_hits=corpus,
        similar_issues=similar,
        keywords=keywords,
    )


def _extract_keywords(text: str) -> list[str]:
    lower = text.lower()
    tokens = set(re.findall(r"[a-zа-яё0-9][a-zа-яё0-9_-]{2,}", lower, re.I))
    domain = {
        "каталог",
        "catalog",
        "отчёт",
        "отчет",
        "report",
        "erp",
        "интеграц",
        "integration",
        "b2b",
        "витрин",
        "elasticsearch",
        "postgresql",
        "заказ",
        "order",
        "продаж",
        "sales",
        "экспорт",
        "export",
        "sla",
        "pii",
    }
    return sorted(tokens & domain | {t for t in tokens if any(d in t for d in domain)})


def _load_bible_sections(keywords: list[str]) -> str:
    bible_path = settings.profile.bible_path
    if not bible_path.exists():
        return ""
    content = bible_path.read_text(encoding="utf-8")
    sections = re.split(r"\n(?=## )", content)
    if not keywords:
        return content[:4000]
    scored: list[tuple[int, str]] = []
    for section in sections:
        lower = section.lower()
        score = sum(1 for kw in keywords if kw in lower)
        if score > 0:
            scored.append((score, section))
    if not scored:
        return "\n\n".join(sections[:3])[:4000]
    scored.sort(key=lambda x: -x[0])
    return "\n\n".join(s for _, s in scored[:5])[:6000]


def _search_corpus(keywords: list[str], limit: int | None = None) -> list[dict[str, str]]:
    corpus_dir = settings.profile.corpus_dir
    limit = limit or settings.profile.max_similar
    if not corpus_dir.exists() or not keywords:
        return []
    hits: list[tuple[int, dict[str, str]]] = []
    for path in sorted(corpus_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        lower = text.lower()
        score = sum(1 for kw in keywords if kw in lower)
        if score > 0:
            excerpt = text[:1200] + ("..." if len(text) > 1200 else "")
            title = path.stem.replace("-", " ").title()
            hits.append((score, {"title": title, "path": str(path.relative_to(settings.context_dir.parent.parent)), "excerpt": excerpt}))
    hits.sort(key=lambda x: -x[0])
    return [h for _, h in hits[:limit]]


def _load_similar_issues(issue: Issue, keywords: list[str]) -> list[dict[str, str]]:
    path = settings.profile.similar_issues_path
    max_similar = settings.profile.max_similar
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("issues", data) if isinstance(data, dict) else data
    scored: list[tuple[int, dict]] = []
    for item in items:
        blob = f"{item.get('summary', '')} {item.get('component', '')} {' '.join(item.get('labels', []))}".lower()
        score = sum(1 for kw in keywords if kw in blob)
        if issue.component and item.get("component") == issue.component:
            score += 2
        if score > 0:
            scored.append((score, item))
    scored.sort(key=lambda x: -x[0])
    return [
        {"key": i["key"], "summary": i["summary"], "outcome": i.get("outcome", "")}
        for _, i in scored[:max_similar]
    ]
