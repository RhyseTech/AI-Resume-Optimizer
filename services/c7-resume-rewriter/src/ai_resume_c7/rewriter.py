from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from .config import settings


class RewriteRejected(ValueError):
    pass


# ---------------------------------------------------------------------------
# Evidence extraction
# ---------------------------------------------------------------------------

def evidence_spans(resume_json: dict[str, Any]) -> dict[str, str]:
    """Return a mapping of span_id -> raw text for every source span in the resume."""
    spans: dict[str, str] = {}
    for skill in resume_json.get("skills_inventory", []):
        span = skill.get("source_span")
        if span:
            spans[span["span_id"]] = span["text"]
    for section in resume_json.get("sections", []):
        for entry in section.get("entries", []):
            span = entry.get("source_span")
            if span:
                spans[span["span_id"]] = span["text"]
    return spans


# ---------------------------------------------------------------------------
# Resume mutation — apply a rewritten text back into resume_json
# ---------------------------------------------------------------------------

def _apply_change(resume_json: dict[str, Any], target_field: str, after_text: str) -> None:
    """
    Mutate resume_json in-place, writing after_text to the location named by
    target_field.  target_field uses dotted-path notation, e.g.:
        "sections.0.entries.0.text"
        "skills_inventory.2.text"
        "contact_info.summary"
    Silently skips if the path does not resolve — the caller logs the diff
    regardless.
    """
    parts = target_field.split(".")
    node: Any = resume_json
    try:
        for part in parts[:-1]:
            node = node[int(part)] if isinstance(node, list) else node[part]
        leaf = parts[-1]
        if isinstance(node, list):
            node[int(leaf)] = after_text
        else:
            node[leaf] = after_text
    except (KeyError, IndexError, TypeError, ValueError):
        # Path does not resolve — non-fatal; diff entry is still recorded
        pass


# ---------------------------------------------------------------------------
# Pre-gate validation
# ---------------------------------------------------------------------------

def validate_gate(resume_json: dict, gate_passed: bool, approved_changes: list[dict]) -> None:
    """Raise RewriteRejected if the C5 gate failed or evidence refs are missing."""
    if not gate_passed:
        raise RewriteRejected("C5 truth gate did not pass")
    spans = evidence_spans(resume_json)
    for change in approved_changes:
        ref = change.get("source_evidence_ref")
        if not ref or ref not in spans:
            raise RewriteRejected(
                f"missing evidence for {change.get('target_field', 'change')}"
            )


# ---------------------------------------------------------------------------
# Groq API call
# ---------------------------------------------------------------------------

def _call_groq(source_text: str, change: dict) -> tuple[str, dict]:
    """
    Call Groq and return (after_text, usage_dict).
    usage_dict has keys: prompt_tokens, completion_tokens, total_tokens.
    Raises RewriteRejected on permanent failure.
    """
    if not settings.groq_api_key:
        raise RewriteRejected("GROQ_API_KEY is not configured")

    system = (
        "You are an expert resume editor. Rewrite the supplied source text to seamlessly incorporate the instructions from approved_change. "
        "Integrate any requested skills naturally and organically into the sentence structure. "
        "Do NOT just append a comma and the skill name. Do NOT add lists like 'Skills: X'. "
        "Do not add any other unrelated facts, employers, or dates. "
        "Return JSON only with one string field: after_text."
    )
    if "remediation_feedback" in change:
        system += "\n\nCRITICAL INSTRUCTION: You failed a strict constraint on your previous attempt. Read 'remediation_feedback' in the user prompt and correct your mistake!"

    user = json.dumps(
        {"source_text": source_text, "approved_change": change}, ensure_ascii=False
    )
    request_body = {
        "model": settings.groq_model,
        "temperature": 0,
        "max_tokens": 300,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    last_error: Exception | None = None
    for attempt in range(settings.groq_max_retries + 1):
        try:
            with httpx.Client(timeout=settings.groq_timeout_seconds, verify=False) as client:
                resp = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers=headers,
                    json=request_body,
                )
                resp.raise_for_status()
                body = resp.json()
                content = body["choices"][0]["message"]["content"]
                result = json.loads(content)
                if not isinstance(result.get("after_text"), str) or not result["after_text"].strip():
                    raise RewriteRejected("Groq returned an invalid rewrite payload")
                usage = body.get("usage", {})
                return result["after_text"], {
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                }
        except RewriteRejected:
            raise
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as error:
            last_error = error
            if attempt < settings.groq_max_retries:
                time.sleep(settings.groq_retry_backoff_seconds * (2 ** attempt))
    raise RewriteRejected(f"rewrite provider failed after retries: {last_error}")


# ---------------------------------------------------------------------------
# Post-generation constraint checks (all 5 flags)
# ---------------------------------------------------------------------------

_SUPERLATIVES = re.compile(
    r"\b(best|greatest|leading|top|premier|outstanding|exceptional|unparalleled|"
    r"world-class|superior|excellent|state-of-the-art)\b",
    re.IGNORECASE,
)
_PROPER_NOUN = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b")
_NUMBERS = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


def post_validate(source_text: str, after_text: str, change: dict) -> None:
    """
    Enforce all five constraint flags against the generated after_text.
    Raises RewriteRejected on any violation.
    """
    flags = set(change.get("constraint_flags", []))

    # preserve_exact — text must be identical
    if "preserve_exact" in flags and source_text != after_text:
        raise RewriteRejected("preserve_exact violation: text was modified")

    # no_metric_invention — no new numbers may appear
    if "no_metric_invention" in flags:
        source_nums = set(_NUMBERS.findall(source_text))
        after_nums = set(_NUMBERS.findall(after_text))
        invented = after_nums - source_nums
        if invented:
            raise RewriteRejected(
                f"no_metric_invention violation: new numbers introduced {invented}"
            )

    # do_not_add — no new proper nouns (company names, tools, etc.)
    if "do_not_add" in flags:
        source_proper = set(_PROPER_NOUN.findall(source_text))
        after_proper = set(_PROPER_NOUN.findall(after_text))
        added = after_proper - source_proper
        if added:
            raise RewriteRejected(
                f"do_not_add violation: new proper nouns introduced {added}"
            )

    # do_not_amplify — no superlatives added, no new numbers that are larger
    if "do_not_amplify" in flags:
        source_sup = set(_SUPERLATIVES.findall(source_text))
        after_sup = set(_SUPERLATIVES.findall(after_text))
        new_sup = {w.lower() for w in after_sup} - {w.lower() for w in source_sup}
        if new_sup:
            raise RewriteRejected(
                f"do_not_amplify violation: superlatives added {new_sup}"
            )
        # Also check for any amplified numbers (new number > any source number)
        source_nums = [float(n.rstrip("%").replace(",", "")) for n in _NUMBERS.findall(source_text)]
        after_nums = [float(n.rstrip("%").replace(",", "")) for n in _NUMBERS.findall(after_text)]
        src_max = max(source_nums) if source_nums else None
        for n in after_nums:
            if src_max is not None and n > src_max:
                raise RewriteRejected(
                    f"do_not_amplify violation: amplified number {n} > source max {src_max}"
                )

    # require_evidence — after_text must not be empty
    if "require_evidence" in flags and not after_text.strip():
        raise RewriteRejected("require_evidence violation: rewritten text is empty")


# ---------------------------------------------------------------------------
# Full diff validation
# ---------------------------------------------------------------------------

def _validate_diff(before_text: str, after_text: str, change: dict) -> None:
    """
    For non-preserve_exact changes, assert the text actually changed.
    For preserve_exact changes, assert it did NOT change.
    """
    flags = set(change.get("constraint_flags", []))
    if "preserve_exact" in flags:
        if before_text != after_text:
            raise RewriteRejected("preserve_exact: diff shows text was modified")
    else:
        if before_text == after_text:
            raise RewriteRejected(
                "rewrite produced no change — Groq returned the same text"
            )


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def rewrite(
    resume_json: dict,
    gate_passed: bool,
    approved_changes: list[dict],
    analysis_id: str | None = None,
) -> dict:
    """
    Orchestrate the full rewrite:
      1. Pre-gate validation (C5 result + evidence refs)
      2. For each approved change:
         a. Call Groq
         b. Post-validate (all 5 flags)
         c. Validate full diff
         d. Apply after_text into resume_json (mutation)
         e. Record change diff
      3. Accumulate token usage and compute cost
      4. Return updated resume_json + diff list + usage

    NEVER returns a result unless all checks for ALL changes pass.
    On any failure, raise RewriteRejected (caller must not persist).
    """
    validate_gate(resume_json, gate_passed, approved_changes)
    spans = evidence_spans(resume_json)

    # Work on a deep copy so we only commit on full success
    import copy
    working_resume = copy.deepcopy(resume_json)

    results = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0

    for change in approved_changes:
        before_text = spans[change["source_evidence_ref"]]

        # Call Groq with Remediation wrapper
        try:
            from .remediation import attempt_rewrite_with_remediation
            after_text, usage = attempt_rewrite_with_remediation(before_text, change)
        except RewriteRejected as e:
            print(f"C7 Rewriter skipped change for {change.get('source_evidence_ref')} after retries: {e}")
            raise

        # Apply mutation into working copy
        _apply_change(working_resume, change["target_field"], after_text)

        # Accumulate token usage
        total_prompt_tokens += usage["prompt_tokens"]
        total_completion_tokens += usage["completion_tokens"]
        total_tokens += usage["total_tokens"]

        results.append({
            "target_field": change["target_field"],
            "before_text": before_text,
            "after_text": after_text,
            "source_evidence_ref": change["source_evidence_ref"],
            "constraint_flags": change.get("constraint_flags", []),
            "related_check_code": "C5-PASS",
        })

    # Compute cost estimate
    cost_usd = round(
        (total_prompt_tokens / 1000) * settings.groq_cost_per_1k_tokens
        + (total_completion_tokens / 1000) * settings.groq_cost_per_1k_tokens,
        6,
    )

    return {
        "resume_json": working_resume,   # mutated copy with all changes applied
        "changes": results,              # full before/after diff list
        "gate_passed": True,
        "analysis_id": analysis_id,
        "token_usage": {
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "total_tokens": total_tokens,
        },
        "groq_estimated_cost_usd": cost_usd,
    }
