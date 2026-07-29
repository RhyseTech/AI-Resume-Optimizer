from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

CONTRACT_VERSION = "1.0.0"
_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas" / "v1"


def _validate(name: str, payload: dict[str, Any]) -> None:
    schema = json.loads((_SCHEMA_DIR / name).read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(payload), key=lambda error: list(error.path))
    if errors:
        details = "; ".join(f"{list(error.path)}: {error.message}" for error in errors)
        raise ValueError(details)


def validate_resume(payload: dict[str, Any]) -> None:
    _validate("resume.schema.json", payload)


def validate_jd(payload: dict[str, Any]) -> None:
    _validate("jd.schema.json", payload)


def validate_rewrite_plan(payload: dict[str, Any]) -> None:
    _validate("rewrite-plan.schema.json", payload)
