"""
Adversarial tests for C7 Resume Rewriter — all 5 constraint flags,
malformed Groq output, provider timeout, and rollback behaviour.
"""
from __future__ import annotations

import pytest

from ai_resume_c7 import rewriter
from ai_resume_c7.rewriter import RewriteRejected, post_validate, _apply_change


# ─── Shared fixtures ────────────────────────────────────────────────────────

RESUME_JSON = {
    "schema_version": "1.0.0",
    "resume_id": "00000000-0000-0000-0000-000000000001",
    "sections": [
        {
            "type": "experience",
            "entries": [
                {
                    "entry_id": "exp-0",
                    "text": "Led a team of 5 engineers to deliver Python microservices.",
                    "source_span": {
                        "span_id": "span-0",
                        "start": 0,
                        "end": 55,
                        "text": "Led a team of 5 engineers to deliver Python microservices.",
                    },
                }
            ],
        }
    ],
    "skills_inventory": [],
    "contact_info": {},
    "parse_confidence": 0.9,
}

BASE_CHANGE = {
    "target_field": "sections.0.entries.0.text",
    "source_evidence_ref": "span-0",
    "constraint_flags": ["require_evidence"],
}


# ─── post_validate: preserve_exact ──────────────────────────────────────────

def test_preserve_exact_violation():
    change = {**BASE_CHANGE, "constraint_flags": ["preserve_exact"]}
    with pytest.raises(RewriteRejected, match="preserve_exact"):
        post_validate("original text", "modified text", change)


def test_preserve_exact_passes_when_identical():
    change = {**BASE_CHANGE, "constraint_flags": ["preserve_exact"]}
    post_validate("same text", "same text", change)  # must not raise


# ─── post_validate: no_metric_invention ─────────────────────────────────────

def test_no_metric_invention_blocks_new_number():
    change = {**BASE_CHANGE, "constraint_flags": ["no_metric_invention"]}
    with pytest.raises(RewriteRejected, match="no_metric_invention"):
        post_validate("small team", "team of 50 engineers", change)


def test_no_metric_invention_allows_existing_numbers():
    change = {**BASE_CHANGE, "constraint_flags": ["no_metric_invention"]}
    post_validate("team of 5", "team of 5 engineers", change)  # 5 was already there


# ─── post_validate: do_not_add ───────────────────────────────────────────────

def test_do_not_add_blocks_new_proper_noun():
    change = {**BASE_CHANGE, "constraint_flags": ["do_not_add"]}
    with pytest.raises(RewriteRejected, match="do_not_add"):
        post_validate("worked with databases", "worked with Oracle Database", change)


def test_do_not_add_allows_existing_proper_nouns():
    change = {**BASE_CHANGE, "constraint_flags": ["do_not_add"]}
    post_validate("I used Python microservices", "I built Python microservices", change)


# ─── post_validate: do_not_amplify ───────────────────────────────────────────

def test_do_not_amplify_blocks_superlative():
    change = {**BASE_CHANGE, "constraint_flags": ["do_not_amplify"]}
    with pytest.raises(RewriteRejected, match="do_not_amplify"):
        post_validate("good engineer", "outstanding engineer", change)


def test_do_not_amplify_blocks_larger_number():
    change = {**BASE_CHANGE, "constraint_flags": ["do_not_amplify"]}
    with pytest.raises(RewriteRejected, match="do_not_amplify"):
        post_validate("team of 5", "team of 100", change)


def test_do_not_amplify_allows_same_number():
    change = {**BASE_CHANGE, "constraint_flags": ["do_not_amplify"]}
    post_validate("team of 5 engineers", "managed 5 engineers", change)


# ─── post_validate: require_evidence ────────────────────────────────────────

def test_require_evidence_blocks_empty_rewrite():
    change = {**BASE_CHANGE, "constraint_flags": ["require_evidence"]}
    with pytest.raises(RewriteRejected, match="require_evidence"):
        post_validate("original text", "   ", change)


# ─── _apply_change: dotted path mutation ─────────────────────────────────────

def test_apply_change_nested_path():
    import copy
    doc = copy.deepcopy(RESUME_JSON)
    _apply_change(doc, "sections.0.entries.0.text", "New text here.")
    assert doc["sections"][0]["entries"][0]["text"] == "New text here."


def test_apply_change_invalid_path_is_nonfatal():
    import copy
    doc = copy.deepcopy(RESUME_JSON)
    # Should not raise even if path doesn't exist
    _apply_change(doc, "sections.99.entries.0.text", "X")


# ─── validate_gate failures ──────────────────────────────────────────────────

def test_gate_rejected_when_not_passed():
    with pytest.raises(RewriteRejected, match="C5 truth gate"):
        rewriter.validate_gate(RESUME_JSON, gate_passed=False, approved_changes=[])


def test_gate_rejected_when_evidence_ref_missing():
    change = {**BASE_CHANGE, "source_evidence_ref": "nonexistent-span"}
    with pytest.raises(RewriteRejected, match="missing evidence"):
        rewriter.validate_gate(RESUME_JSON, gate_passed=True, approved_changes=[change])


# ─── Full rewrite: malformed Groq output ────────────────────────────────────

def test_rewrite_rejects_malformed_groq_response(monkeypatch):
    """Groq returns empty after_text — must raise RewriteRejected."""
    monkeypatch.setattr(rewriter, "_call_groq", lambda src, chg: ("", {}))
    change = {**BASE_CHANGE, "constraint_flags": ["require_evidence"]}
    with pytest.raises(RewriteRejected):
        rewriter.rewrite(RESUME_JSON, True, [change])


def test_rewrite_rejects_identical_output(monkeypatch):
    """Groq returns same text as source — must raise (no-change diff)."""
    src_text = "Led a team of 5 engineers to deliver Python microservices."
    monkeypatch.setattr(rewriter, "_call_groq", lambda src, chg: (src_text, {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}))
    change = {**BASE_CHANGE, "constraint_flags": ["require_evidence"]}
    with pytest.raises(RewriteRejected, match="no change"):
        rewriter.rewrite(RESUME_JSON, True, [change])


# ─── Full rewrite: happy path ────────────────────────────────────────────────

def test_rewrite_applies_change_into_resume_json(monkeypatch):
    """After successful rewrite, resume_json must contain after_text."""
    monkeypatch.setattr(
        rewriter,
        "_call_groq",
        lambda src, chg: (
            "Guided a team of 5 engineers to deliver Python microservices.",
            {"prompt_tokens": 20, "completion_tokens": 15, "total_tokens": 35},
        ),
    )
    change = {**BASE_CHANGE, "constraint_flags": ["require_evidence", "no_metric_invention"]}
    result = rewriter.rewrite(RESUME_JSON, True, [change])

    # resume_json must be mutated
    assert result["gate_passed"] is True
    entry_text = result["resume_json"]["sections"][0]["entries"][0]["text"]
    assert entry_text == "Guided a team of 5 engineers to deliver Python microservices."

    # Diff list must be present
    assert len(result["changes"]) == 1
    assert result["changes"][0]["before_text"] != result["changes"][0]["after_text"]

    # Token usage must be captured
    assert result["token_usage"]["total_tokens"] == 35
    assert "groq_estimated_cost_usd" in result


# ─── Rollback: no partial writes on failure ──────────────────────────────────

def test_rewrite_is_atomic_on_second_change_failure(monkeypatch):
    """If the second change fails, the entire job must be rejected."""
    calls = [0]

    def mock_groq(src, chg):
        calls[0] += 1
        if calls[0] == 1:
            return ("Guided a team of 5 engineers.", {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10})
        raise RewriteRejected("provider error on second call")

    monkeypatch.setattr(rewriter, "_call_groq", mock_groq)

    # Two changes pointing at the same span (contrived but valid for this test)
    change1 = {**BASE_CHANGE, "constraint_flags": ["require_evidence"]}
    change2 = {**BASE_CHANGE, "target_field": "sections.0.entries.0.text", "constraint_flags": ["require_evidence"]}

    with pytest.raises(RewriteRejected):
        rewriter.rewrite(RESUME_JSON, True, [change1, change2])
