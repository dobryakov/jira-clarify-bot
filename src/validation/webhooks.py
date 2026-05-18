from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMA_DIR = ROOT / "schemas" / "webhooks"


@lru_cache(maxsize=4)
def _load_schema(name: str) -> dict[str, Any]:
    path = SCHEMA_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def validate_issue_created(payload: dict[str, Any]) -> None:
    jsonschema.validate(payload, _load_schema("issue-created.schema.json"))


def validate_comment_added(payload: dict[str, Any]) -> None:
    jsonschema.validate(payload, _load_schema("comment-added.schema.json"))


def format_validation_error(exc: ValidationError) -> str:
    path = ".".join(str(p) for p in exc.absolute_path) or "(root)"
    return f"{path}: {exc.message}"
